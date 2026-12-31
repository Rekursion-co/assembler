"""How a load of the long mill is put together from played moves: a person loads both halves of the bed, then one cutter after the other works.

The lists of design/LongMill/data/moves.csv hold every cutter over the largest blank, once for each height of blank. A job takes the lowest of these heights that is
enough, because a long cutter only fits over a low blank, and may only use ways that were played at this height.
Between aluminium and steel stands a step of its own (finding F154): a person cleans both halves, changes trays and chip bin and confirms it. What lay on the bed last
stands in the records of the unit, so neither the list of jobs nor a new start of the program can leave the step out.
Low blanks for short cutters stand on second strips (finding F211). No switch sees these, so a person confirms them too, and the records keep whether they are on.
The touch probe finds every blank before anything cuts, as in the mill cell. The order of the cutters comes from the milling programs (disc.py).
A load is either blanks on the bed or bars whose ends an angle head drills (ends.py). The angle heads hang in a rack at the front. No sensor sees which head hangs where, so a person
confirms the rack before each load of bars. A bar that is longer than the bed comes twice, the second time turned end for end. The plates over the pit stay in (finding F155).
A turntable with a control of its own can hold a blank. Then the milling program has M21 wherever the part has to turn: the cutter goes up, Turntable go is on until the table has moved and says that it is ready (finding F237).
"""

import math, re
import disc, ends

ANGLE = 22.5  # degrees between two places of the disc
FULL = disc.FULL
OWN = (
    'bed swept',
    'strips looked at',
    'trays looked at',
    'cutters changed',
    'heads looked at',
)  # steps without a move, which no played list has
METALS = dict(alu='aluminium', steel='steel')
TABLE = 'lets the table turn', 'waits for the table'  # between two cuts of a program with M21
HEADS = 'angle heads'  # the played list of the rack and the ends of bars


def words(moves):
    """The mill cell and this one do the same with a tool, and say it with other words. From here on they are the words of the mill cell."""
    for r in moves:
        if r['what'] == 'changes hands' and r['act'] == 'gone':
            r['what'] = 'spindle lets go' if ' in the spindle ' in r['piece'] else 'spindle clamps'


def made(name):
    return bool(re.fullmatch(r'(bed|ends) at \d+ mm', name))


def heights(q):
    return sorted({int(m[1]) for n in q['played'] if (m := re.fullmatch(r'tools \d+ at (\d+) mm', n))})


def named(high, top, stands='bed'):
    """The list for a load of this height. high: heights of blanks that were played. None: so high a blank was not."""
    return next((f"{'ends' if stands == 'end' else 'bed'} at {h} mm" for h in high if top <= h), None)


def of(q, name):
    """The played lists whose ways this one may use."""
    if not made(name):
        return [name]
    L = [n for n in q['played'] if n.startswith('tools ') and n.endswith(name.partition(' ')[2])] + ['loading']
    return L + [HEADS] * name.startswith('ends')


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
        if n in ('loading', HEADS):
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
    # over the bed each cutter comes in and goes out where the bridge was played on its way back to the front. Wide cutters were played further out, round the corner
    out['start'] = {f'{unit}/X': next(r[3][f'{unit}/X'] for B in out['tool'].values() for r in B if r[2] == 'bridge to the setter'), f'{unit}/Y': out['turns']}  # fmt: skip
    out['span'] = min(y), max(y)  # the bed looks the same from its front to its back: only some cutters were played along all of it  # fmt: skip
    out['low'] = 0
    stands, _, high, _ = name.split()
    if lower := [k for k in heights(q) if k < int(high)]:
        # the highest blanks were only played further back. In front of them the axes went to the same places in the list of lower blanks, and for those too_near() asks
        less = blocks(q, f'{stands} at {lower[-1]} mm')['span']
        out['low'], out['bare'] = lower[-1], round(out['span'][0] - less[0], 1)
        out['span'] = min(out['span'][0], less[0]), max(out['span'][1], less[1])
    first = next(B for B in out['tool'].values())
    out['first'] = next(r[3] for r in first if f'{unit}/Disc' in r[3])
    begin = out['first'][f'{unit}/Disc']
    out['place'] = [round((begin - ANGLE * k) % 360.0, 3) for k in range(FULL)]
    q[key] = out
    return out


def too_near(q, name, boxes):
    """'' or which of these (name, x0, y0, x1, y1, top) is too high for the front of the bed, where the carriage comes low while a short cutter is measured. The list of its height was only played further back."""
    B = blocks(q, name)
    for what, _, y0, _, _, top in boxes:
        if top > B['low'] + 0.01 and y0 < B.get('bare', 0.0) - 0.01:
            return f"{what} is {top:g} mm high and begins {y0:g} mm behind the front of the bed. Over {B['low']} mm it has to begin at least {B['bare']:g} mm behind it"
    return ''


def racks(q):
    """The played moves of the angle heads: {head: (from the rack, to the rack, places over the bed where the spindle stood with it)}, in the order of the rack."""
    if 'racks' in q:
        return q['racks']
    out, at, now = {}, {}, None
    for r in q['lists'][HEADS]:
        at |= {k[-1]: v for k, v in r[3].items()}
        if r[1] == 'rack':
            if r[2] == 'to the rack' and now is None:
                now, part = [[], [], []], 0
            now[part].append(list(r[:8]))
            if r[2] == 'spindle clamps' and r[4] == 'gone':
                name = r[5].removeprefix('head ')
            if r[2] == 'up' and part:
                out[name], now = now, None
        elif r[1] == 'ends':
            part = 1
            if r[2] == 'to the end of a bar' and (at['X'], at['Y']) not in now[2]:
                now[2].append((at['X'], at['Y']))
    q['racks'] = out
    return out


def lies(name, f, at, block, thick):
    """Where a point of this program comes to on the bed, and how much higher its blank stands than one on the strips.
    at: corner of the blank, how wide it stands across the bed and how long along it. On a pallet of the mill cell comes the corner on the pallet first, then that of the pallet.
    thick: of such a pallet. It lies on the bare strips and has boards of its own under its blanks, as thick as those of the bed.
    """
    import jobs

    mine, _, pallet = at.partition('@')
    turned = half(at) == 2
    if pallet:
        x1, y1, wide, _ = (float(v) for v in pallet.split(','))
        on = jobs.on_pallet(mine, block)
        # its long side lies along the bed, and its zero corner is the one on the right in front
        return (lambda x, y: (lambda u, v: (x1 + wide - v, y1 + u))(*on(x, y))), thick
    x0, y0, a, b = (float(v) for v in mine.split(',')[:4])
    if any(
        abs(p - r) > 0.06 for p, r in zip(sorted((a, b)), sorted(block[:2]))
    ):  # one table has one decimal, the other one two
        raise ValueError(
            f'{name}, {f}: the blank of the program is {block[0]:g} x {block[1]:g} mm, and the list of loads has {a:g} x {b:g}'
        )
    if turned:  # end for end: its right side is on the left now
        return (lambda x, y: (x0 + y, y0 + b - x)), 0.0
    if block[0] >= block[1]:  # its longer side lies along the bed, and a square one lies like that too
        return (lambda x, y: (x0 + block[1] - y, y0 + x)), 0.0
    return (lambda x, y: (x0 + x, y0 + y)), 0.0


def turned(f, at, block):
    """By how many degrees this blank lies turned on the bed, against the clock from above. The sheet for the person says the same number."""
    to = lies('', f, at, block, 0.0)[0]
    (x0, y0), (x1, y1) = to(0.0, 0.0), to(1.0, 0.0)
    return {(1, 0): 0, (0, 1): 90, (-1, 0): 180, (0, -1): 270}[round(x1 - x0), round(y1 - y0)]


def half(at):
    """1 or 2 for a bar that is longer than the bed and comes twice, the second time turned end for end. 0 for all others."""
    more = at.partition('@')[0].split(',')[4:]
    if more and more[0] not in ('1', '2'):
        raise ValueError(f'"{at}" does not say which half of the bar it is')
    return int(more[0]) if more else 0


def halved(name, block, tools, which):
    """The blocks of a drilling program with the holes of one half of the bar only. The bar is parted beside its middle, where no hole is.
    Each half counts from its own end, because there the bar meets the next one. So holes in both halves are as far from each other as the bar is long: a bar that is 0.3 mm too long carries this in its middle.
    """
    spots = [(x - r, x + r) for b in tools for x, _, r in b['spots']]
    middle = block[0] / 2
    try_ = sorted((d * s for d in range(int(middle)) for s in (1, -1)), key=abs)
    cut = next((middle + d for d in try_ if not any(a - 1 < middle + d < b + 1 for a, b in spots)), middle)
    mine = lambda x: (x < cut) == (which == 1)  # noqa: E731
    out, new = [], {}
    for k, b in enumerate(tools):
        way = [p for p in b['way'] if mine(p[0])]
        for p, q in zip(b['way'], b['way'][1:]):
            if mine(p[0]) != mine(q[0]) and min(p[2], q[2]) < 0:
                raise ValueError(
                    f'{name}: {b["name"]} cuts across the middle of a bar that has to be turned end for end'
                )
        if way:
            new[k] = len(out)
            out.append(b | dict(way=way, spots=[s for s in b['spots'] if mine(s[0])]))
            out[-1]['after'] = {new[j] for j in b['after'] if j in new}
    return out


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


def order(q, p):
    """The cutters of a load one after the other, each with its blocks of the programs: [(cutter, blocks)]. A list without programs (a dry run) works as its cutters stand there."""
    import jobs

    if p.get('dry'):
        return [(c, None) for c in p['cutters']]
    L = p.get('order') or p.get('cutters', ())
    return jobs.turns(q, p | dict(name=p['load'], order=list(L)), 'LongMill')


def rows(q, unit, spec):
    """One load."""
    import jobs

    name = spec['list']
    if why := refused(q, spec):
        raise ValueError(why)
    p = params(q, spec, dict(spec['par']))
    B, one = blocks(q, name), p | dict(name=p['load'])
    if not p.get('dry') and (why := too_near(q, name, [s[5] for s in jobs.all_stand(q, one, unit)] + [tuple(b) for b in one.get('bars', ())])):  # fmt: skip
        raise ValueError(f"{p['load']}: {why}")
    look = [0, 'load', 'trays looked at', {}, '', '', '', unit]
    front, home = B['front'][:8], jobs.home(q, unit, 'loading')
    out = []
    life = q['values']['wear_h_steel' if p['metal'] == 'steel' else 'wear_h_soft']
    work = iter(order(q, p))
    want = p.get('order') or p.get('cutters', ())
    parts = disc.stages(one | dict(order=list(want)))
    try:
        filled = disc.fill(parts, p.get('disc'), p.get('worn'), life, disc.often(q))
    except ValueError as e:
        raise ValueError(f"{p['load']}: {e}")
    changed = lambda now, new: [0, 'load', 'cutters changed', {}, '', '', '', unit, None, dict(now=now, fresh=[c for *_, c, f in new if f])]  # fmt: skip
    new, now = filled[0][1:]
    if new:  # on the same visit in which the bridge stands at the back
        k = 'clean front' if p['clean'] else 'at front'
        p[k] += '. ' + disc.say('LongMill', new, p.get('disc'))
    groups, heads = [], []
    if p.get('stands') == 'end':
        heads = ends.bars(q, one, jobs.found, jobs.gcode)
        usual = [*racks(q)]
        groups = ends.needed([b['tool'] for bar in heads for e in bar['ends'] for b in e[3]], len(usual))
        hangs = [ends.rack(g, usual) for g in groups]
        p['at front'] += '. ' + hung(hangs[0], usual)
    if p['clean']:
        out += [*visit(B, unit, (p['clean front'], p['clean back'])), [0, 'load', 'bed swept', {}, '', '', '', unit]]
    out += visit(B, unit, (p['at front'], p['at back']))
    if p['restrip']:
        out.append([0, 'load', 'strips looked at', {}, '', '', '', unit])
    if new:
        out.append(changed(now, new))
    if groups:
        out.append([0, 'load', 'heads looked at', {}, '', '', '', unit, None, dict(rack=told(hangs[0]))])
    out += [look, front]
    C_, stops = p.get('cutters', ()), int(p.get('stops', 0))
    total = len(want) + sum(map(len, groups))
    pause = {math.ceil(total * (i + 1) / (stops + 1)) for i in range(stops)}
    done, first = 0, True

    def again_(words, *more):
        """The bridge goes home, a person works at the open doors, and the bridge comes to the front once more."""
        return [front, *home, *visit(B, unit, words), *more, look, front]

    for k, (stand, new, now) in enumerate(filled):
        if k:  # a person sets the boring head to its next size
            out += again_((disc.say('LongMill', new, p.get('disc') or 1), ''), changed(now, new)) if new else []
            first = first or bool(new)
        for _ in parts[k]['order']:
            c, own = next(work)
            if done in pause and done:
                out += again_((full(p), ''))
                first = True
            done += 1
            T = [[*r[:3], dict(r[3]), *r[4:8]] for r in B['tool'][disc.kind(c)]]
            if first:  # from the middle of the beam, as the first cutter of a played list
                i = next(i for i, r in enumerate(T) if f'{unit}/Disc' in r[3])
                T[i][3] = B['first'] | T[i][3]
                first = False
            turn = f'{unit}/Disc'
            by = B['place'][stand[c] - 1] - next(r[3][turn] for r in T if turn in r[3])
            for r in T:
                if turn in r[3]:
                    r[3][turn] = round((r[3][turn] + by) % 360.0, 3)
            at = [i for i, r in enumerate(T) if r[1] == 'mill']
            if not p.get('dry'):
                T[at[0]][3] |= B['start']
            more = {}
            if c == disc.PROBE:
                T[at[0] : at[-1] + 1] = [[T[at[0]][0], *r] for r in jobs.found_first(q, one, T, at, unit, B['span'])]
            else:
                way, more = jobs.cutting(q, one, c, T[at[0] : at[-1] + 1], unit, B['span'], own)
                if way:
                    cuts = [
                        [T[at[0]][0], 'mill', 'cuts', w['to'], '', '', '', unit, w]
                        for w in jobs.parted(q['units'][unit], way)
                    ]
                    table = [[T[at[0]][0], 'turn', w, {}, '', '', '', unit] for w in TABLE]
                    T[at[0] + 1 : at[-1] + 1] = [r for n, c_ in enumerate(cuts) for r in ([*table, c_] if n else [c_])]
                if p.get('check_again', True):
                    T = jobs.again(T)
            # from the setter the bridge goes to the first place behind it where the disc has turned
            i = max(i for i, r in enumerate(T) if r[2] == 'beside the disc')
            T[i] = [*T[i][:3], T[i][3] | {f'{unit}/Y': B['turns']}, *T[i][4:]]
            out += [[*r[:9], *[None] * (9 - len(r)), more | dict(cutter=c, pallet=p['load']) | (r[9] if len(r) > 9 and r[9] else {})] for r in T]  # fmt: skip
    out += [front, *home]
    for g, group in enumerate(
        groups
    ):  # a visit of a person begins and ends at home. Between two heads the bridge stays at the rack
        if g:
            ask = [0, 'load', 'heads looked at', {}, '', '', '', unit, None, dict(rack=told(hangs[g]))]
            out += [*visit(B, unit, (hung(hangs[g], usual), '')), ask, look, *home]
        for i, h in enumerate(group):
            if done in pause:
                out += [*home * bool(i), *visit(B, unit, (full(p), '')), look, *home]
            done += 1
            R = racks(q)
            place = usual[hangs[g][h] - 1]  # its moves are those of the head that usually hangs there
            take, back, nodes = R[place]
            T = [[*r[:3], dict(r[3]), *r[4:8]] for r in take]
            if i and done - 1 not in pause:
                T = T[1:]  # it stands over the rack
            else:  # from home the bridge only came over the first one
                T.insert(1, [*T[1][:3], dict(R[usual[0]][0][1][3]), *T[1][4:]])
            T.append([0, 'ends', 'to the end of a bar', {f'{unit}/X': nodes[0][0], f'{unit}/Y': nodes[0][1]}, '', '', '', unit])  # fmt: skip
            for w, rpm, f in ends.ways(q, one, unit, h, heads, nodes, jobs.quick):
                T.append([0, 'ends', 'drills', w['to'], '', '', '', unit, w, dict(rpm=rpm, program=f)])
            T += [list(r) for r in back]
            out += [[*r[:9], *[None] * (9 - len(r)), dict(cutter=h) | (r[9] if len(r) > 9 else {})] for r in T]
        out += home
    return [[i + 1, *r[1:]] for i, r in enumerate(out)]


def full(p):
    return f'The chip trays are full. Empty all four into the bin for {METALS[p["metal"]]} and put them back'


def hung(at, usual):
    """What the person does at the rack."""
    other = [f'place {k}: {h} in place of {usual[k - 1]}' for h, k in at.items() if usual[k - 1] != h]
    return 'Then look at the rack at the front' + (
        f' and change these angle heads: {", ".join(other)}' if other else ''
    )


def told(at):
    return ', '.join(f'{h} in place {k}' for h, k in sorted(at.items(), key=lambda q: q[1]))


def refused(q, spec):
    """'' or why this load cannot run."""
    p, name = spec.get('par', {}), spec['list']
    if p.get('stands', 'bed') not in ('bed', 'end'):
        return 'only blanks on the bed and ends of bars have programs: tall bases and what needs a vice go to a used mill (finding F155)'
    if name.startswith('ends') != (p.get('stands') == 'end'):
        return f'{name} is not the list for this load: the ways of the angle heads belong to the ends of bars only'
    if int(name.split()[2]) not in heights(q):
        return f'blanks as high as in "{name}" were not played, the highest are {max(heights(q))} mm: the bed is planned anew (finding F211)'
    C_ = p.get('order') or p.get('cutters', ())
    if p.get('metal') not in METALS:
        return 'the load does not say its metal'
    if not C_:
        return 'the load names no cutter'
    if not p.get('dry') and C_[0] != disc.PROBE:
        return 'the probe has to find the blanks before anything cuts, and it does not stand first in the list'
    if len(set(C_)) > FULL:
        return f'the load needs {len(set(C_))} cutters and the disc holds {FULL}'
    if p.get('dry') and len(set(C_)) < len(C_):
        return 'the load names a cutter twice'
    have = blocks(q, name)['tool']
    gone = [c for c in C_ if disc.kind(c) not in have]
    return (
        f'cutter {gone[0]} is too long for blanks of {name.split()[2]} mm, or the long mill does not have it'
        if gone
        else ''
    )
