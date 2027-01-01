"""The turned parts that the line needs, as plain shapes: steps outside and inside along the axis, with their fits and threads.

Three sources: design/Parts/lathe.csv (every drawn turned part, written by design/src/sheets.py from the solids), the round parts of
the machines (design/Machines/*/parts.csv and holes.csv) and the round parts of the four cells (design/<Cell>/data/shapes.csv).
A line that this file does not understand stops it. So no size gets lost without a word.
"""

import csv
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict

DESIGN = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DESIGN / 'src'))
import fits  # noqa: E402
import turnedends  # noqa: E402

CELLS = ('Motors', 'Mill', 'Lathe', 'Gauge')
SPAN = r'from (-?[\d.]+) to (-?[\d.]+)'
STEP = re.compile(r'[Ll]ine (\d+)(?: to 0\.5 mm over)?: (.+?) ' + SPAN)
NEAR = 0.02


def rows(path):
    with open(DESIGN / path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def metal(text):
    """What the chips are: that decides about tray, speed and force."""
    t = text.lower()
    for word, m in (('polyureth', 'rubber'), ('rubber', 'rubber'), ('nbr', 'rubber'), ('laminate', 'laminate'), ('cw004', 'copper'), ('copper', 'copper'), ('boros', 'glass'), ('pom', 'pom'), ('en aw', 'alu'), ('alumin', 'alu'), ('steel or brass', 'steel'), ('brass', 'brass'), ('bronze', 'bronze')):  # fmt: skip
        if word in t:
            return m
    if re.search(r'steel|c45|s235|s275|1\.\d{4}', t):
        return 'steel'
    raise ValueError(f'no metal known for {text}')


def limits(text, d):
    """(nominal, upper, lower) of a diameter with a fit, or None."""
    m = re.search(r'Ø[\d.]+ ([a-zA-Z]+\d+) \(([+-]?[\d.]+)/([+-]?[\d.]+)\)', text)
    if not m:
        return None
    a, b = sorted((float(m[2]), float(m[3])))
    return dict(fit=m[1], low=a, high=b)


def line(text, a, b):
    """One line of the table on a drawing as a step of the shape."""
    q = dict(a=min(a, b), b=max(a, b), d=0.0, fit=None, thread='', what=text, note='')
    m = re.match(r'M([\d.]+)(?:x([\d.]+))?-\d[gH], thread (outside, )?([\d.]+) long(?:, drill ([\d.]+))?', text)
    if m:
        q |= dict(d=float(m[5] or m[1]), thread=f'M{m[1]}' + (f'x{m[2]}' if m[2] else ''), long=float(m[4]))
        return q
    m = re.match(r'countersink Ø([\d.]+) to Ø([\d.]+), ([\d.]+) degrees', text)
    if m:
        return q | dict(d=float(m[1]), d1=float(m[2]), note='cone')
    m = re.match(r'Ø([\d.]+)', text)
    if not m:
        raise ValueError(f'unknown line: {text}')
    q |= dict(d=float(m[1]), fit=limits(text, float(m[1])))
    rest = re.sub(r'^Ø[\d.]+( [a-zA-Z]+\d+ \([^)]*\))?( for M[\d.]+)?( for the head)?', '', text).strip(' ,')
    if rest:
        q['note'] = rest
    return q


def drawn():
    """The parts of design/Parts/lathe.csv."""
    steps, sheet = defaultdict(list), {r['part']: r for r in rows('data/sheets.csv')}
    for r in rows('Parts/lathe.csv'):
        steps[r['part']].append(r['what'])
    cut = {w: r for r in rows('Parts/cut_list.csv') for w in r['for'].split('; ')}
    out = []
    for name, L in steps.items():
        s = sheet[name]
        p = dict(name=name, source='drawing', material=s['material'], metal=metal(s['material']), pieces=int(s['quantity']), outer=[], inner=[], other=[], first='', page=f"{s['file']}, page {s['page']}")  # fmt: skip
        p['form'] = cut[name]['form'] if name in cut else ''
        for t in L:
            if m := re.match(r'Saw round bar Ø([\d.]+), ([\d.]+) long', t):
                p['long'], p['bar'] = round(float(m[2]) - 3, 3), float(m[1])
            elif m := re.match(r'Ground rod Ø([\d.]+)\. Cut [\d.]+ long, face both ends to ([\d.]+), chamfer 0\.5\. Do not turn the outside: line [\d, ]+$', t):  # fmt: skip
                p |= dict(long=float(m[2]), rod=float(m[1]), bar=float(m[1]))
            elif m := re.match(r'Take (.+?), cut [\d.]+ long\. Face both ends to ([\d.]+)\. Break the edges\. (.*)', t):
                p |= dict(long=float(m[2]), tube=m[1])
                got = [line(q[2], float(q[3]), float(q[4])) for q in STEP.finditer(m[3])]
                p['outer'] += [q | dict(stock=True) for q in got[:1]]
                p['inner'] += [q | dict(stock=True) for q in got[1:]]
            elif m := re.match(r'Clamp with the end \w = ([\d.]+) outwards\. Face it(, centre drill)?$', t):
                p['first'] = 'low' if float(m[1]) == 0 else 'high'
                if m[2]:
                    p['other'].append('between centres')
            elif t.startswith('Turn the part round'):
                pass
            elif t.startswith(('Then at the mill', 'Drill for the pins', 'Degrease the core', 'Between centres')):
                p['other'].append(re.split(r': line|, in one go|\.|,', t)[0].lower())
            elif t.startswith('Last, mill half of the disc off'):
                p['other'].append('then at the mill')
            elif m := re.match(r'Turn the core to Ø([\d.]+), rough, ' + SPAN, t):
                p['outer'].append(line(f'Ø{m[1]}', float(m[2]), float(m[3])))
            elif m := STEP.search(t):
                q = line(m[2], float(m[3]), float(m[4]))
                if t.startswith(('Turn line', 'Line')):
                    p['outer'].append(q | dict(stock='stays as the bar comes' in t))
                elif t.startswith(('Drill', 'Centre, then', 'Countersink')):
                    p['inner'].append(q)
                else:
                    raise ValueError(f'{name}: unknown step {t}')
            else:
                raise ValueError(f'{name}: unknown step {t}')
        if 'rod' in p:
            p['outer'] += rest_of_rod(p)
        out.append(p)
    return out


def rest_of_rod(p):
    """The steps of a ground rod name only what is turned. The rest keeps the skin of the rod."""
    fit = re.search(r'(\d+)? ?(h[69])\b', p['material'])
    at, out = 0.0, []
    for q in [*sorted(p['outer'], key=lambda q: q['a']), dict(a=p['long'], b=p['long'])]:
        if q['a'] - at > NEAR:
            out.append(dict(a=at, b=q['a'], d=p['rod'], fit=dict(fit=fit[2], low=None, high=None) if fit else None, thread='', what=f"Ø{p['rod']:g}", note='', stock=True))  # fmt: skip
        at = q['b']
    return out


def of_machines():
    """Round parts of the machines themselves. They have a sheet each, with a size and a list of holes, but no steps for a lathe."""
    out, done = [], {p['name'] for p in drawn()}
    with open(DESIGN / 'data/source.json', encoding='utf-8') as f:
        where = {m: {q['id']: q for q in v['parts']} for m, v in json.load(f).items()}
    H, turned = {}, {(m, no) for (m, no, _), e in turnedends.table().items() if not e[2]}
    for r in rows('Parts/cut_list.csv'):
        names = [
            n for n in r['for'].split('; ') if n not in done and ' ' in n
        ]  # a roller of a feed without steps at the lathe is no part of a machine list
        block = 'round' not in r['form'] and 'tube' not in r['form']
        if block:  # milled from a block, and only its end is turned
            names = [n for n in names if tuple(n.rsplit(' ', 1)) in turned]
        if not names:
            continue
        n = int(r['pieces']) - sum(1 for w in r['for'].split('; ') if w not in names)
        share = Counter()
        for i in range(n):
            share[names[i % len(names)]] += 1
        for name in names:
            m, no = name.rsplit(' ', 1)
            if m not in H:
                H[m] = ({q['no']: q for q in rows(f'Machines/{m}/parts.csv')}, rows(f'Machines/{m}/holes.csv'))
            q, holes = H[m][0].get(no), [h for h in H[m][1] if h['item'] == no]
            if q is None:
                raise ValueError(f'{name} is in the cut list and not in its machine')
            v = [float(x) for x in q['size'].split('x')]
            k = next((k for k in range(3) if abs(v[(k + 1) % 3] - v[(k + 2) % 3]) < NEAR), None)
            if k is None:
                raise ValueError(f'{name} is no round part: {q["size"]}')
            p = dict(name=name, source='machine', material=q['grade'], metal=metal(q['grade']), pieces=share[name], other=[], first='', inner=[], form=r['form'], page=f'Machines/{m}/drawings.pdf')  # fmt: skip
            d, bar = v[(k + 1) % 3], float(r['thickness_or_diameter_mm'])
            ids = re.split(r'[ ;,]+', q['ids'])
            # the holes are written in places of the factory: they belong to one of the equal bodies, or to all bodies of a part that is turned in steps
            row = turnedends.rows_of_steps().get((m, no), (k, []))[1]
            stands = [h for h in holes if h['kind'] in ('spigot', 'stud')]  # the size of the part has its turned ends in it, the size of its body has not
            body = next((w for w in (where[m].get(i) for i in ids) if w and w['id'] in {h['part'] for h in holes} and all(abs(a - b) < NEAR or stands and i == k for i, (a, b) in enumerate(zip(w['size'], v)))), None)  # fmt: skip
            if row:
                a, b = min(w['centre'][k] - w['size'][k] / 2 for w in row), max(w['centre'][k] + w['size'][k] / 2 for w in row)
                body = dict(centre=[(a + b) / 2 if i == k else c for i, c in enumerate(row[0]['centre'])], size=[b - a] * 3)
            long = body['size'][k] if body else v[k]
            step = lambda a, b, d: dict(a=round(a, 3), b=round(b, 3), d=d, fit=dict(fit='h6', low=None, high=None) if abs(bar - d) < NEAR and 'h6' in q['grade'] else None, thread='', what=f'Ø{d:g}', note='', stock=abs(bar - d) < NEAR)  # fmt: skip
            low = body['centre'][k] - long / 2 if row else 0.0
            outer = [step(w['centre'][k] - w['size'][k] / 2 - low, w['centre'][k] + w['size'][k] / 2 - low, w['size'][(k + 1) % 3]) for w in row] or [step(0.0, long, d)]
            p |= dict(long=long, bar=bar, outer=sorted(outer, key=lambda w: w['a']))
            mine = [dict(h, end=turnedends.table().get((m, no, h['joint']))) for h in holes if body and (row or h['part'] == body['id'])]
            drill(p, k, mine, body, max(len(holes), int(q['holes'])))
            if block:
                p |= dict(form='block', long=v[k], outer=[step(0.0, v[k], d)])
                p['other'].append('milled from a block, with flats beside the middle: only its end is turned')
            out.append(p)
    return out


def drill(p, k, holes, body, many):
    """Holes and turned ends in the line of the part become steps. All others are no work for a lathe."""
    if many and not holes:
        p['other'].append('holes whose place on the part is not known')
        return
    beside = 0
    low = body and body['centre'][k] - p['long'] / 2
    more = []
    for h in holes:
        at = [float(h[c]) for c in 'xyz']
        if h['axis'] != 'xyz'[k] or any(abs(at[i] - body['centre'][i]) > NEAR for i in range(3) if i != k):
            beside += h['kind'] not in ('spigot', 'stud')
            if h['kind'] in ('spigot', 'stud'):
                p['other'].append('a turned end beside the middle')
            continue
        z, way, deep, d = at[k] - low, int(h['into']), float(h['depth']), float(h['dia'])
        M = f"M{h['M']}" if h['M'] not in ('', '0') else ''
        step = lambda a, b, d, **q: dict(a=round(min(a, b), 3), b=round(max(a, b), 3), d=d, fit=None, thread='', what=f'Ø{d:g}', note='') | q  # fmt: skip
        if h['kind'] in ('spigot', 'stud'):
            code, _, rod, _ = h.get('end') or ('', 0, False, 0)
            up, down = (x / 1000 for x in fits.limits(d, code)) if code else (None, None)
            fit = code and dict(fit=code, low=None if rod else down, high=None if rod else up) or None
            q = step(z, z + way * deep, d, thread=M, long=deep, what=f'{M} outside' if M else f'Ø{d:g}', fit=fit, stock=rod)
            p['outer'].append(q)
            more.append(q)
            continue
        if h['kind'] not in ('clearance', 'tapped'):
            raise ValueError(f"{p['name']}: unknown hole {h['kind']}")
        long = float(h['thread'] or 0)
        p['inner'].append(step(z, z + way * deep, d, **(dict(thread=M, long=long, what=f'{M} inside') if h['kind'] == 'tapped' else {})))  # fmt: skip
        if h['style']:
            c, s = float(h['cbore']), float(h['cbore_depth'])
            if h['style'] == 'counterbore':
                p['inner'].append(step(z, z + way * s, c))
            else:
                p['inner'].append(step(z, z + way * (c - d) / 2, d, d1=c, note='cone', what=f'countersink Ø{d:g} to Ø{c:g}', way=way))  # fmt: skip
    if beside:
        p['other'].append(f'{beside} hole{"s" * (beside > 1)} beside the middle or across')
    zero = min([0.0, *(q['a'] for q in more)])
    end = max([p['long'], *(q['b'] for q in more)])
    if more:  # what stands beyond the body makes the part longer
        for q in p['outer'] + p['inner']:
            q['a'], q['b'] = round(q['a'] - zero, 3), round(q['b'] - zero, 3)
        p['long'] = round(end - zero, 3)


def of_cells():
    """Round parts of the four cells whose list names the lathe cell as the maker in later lines."""
    out = []
    for cell in CELLS:
        shapes = defaultdict(list)
        for r in rows(f'{cell}/data/shapes.csv'):
            shapes[r['no']].append(r)
        number = {r['name']: r['no'] for r in rows(f'{cell}/data/parts.csv')}
        note = {r['name']: r['note'] for r in rows(f'{cell}/data/parts.csv')}
        check, holes = rows(f'{cell}/build/inspection.csv'), rows(f'{cell}/build/holes.csv')
        for r in rows(f'{cell}/build/cut_list.csv'):
            if r['form'] != 'round':
                continue
            names = r['parts'].split(' + ')
            p = dict(name=f'{cell} {names[0]}', source='cell', material=r['material'], metal=metal(r['material']), pieces=int(r['pieces']), other=[], first='', inner=[], outer=[], form='round', page=f"{cell}/build/drawings.pdf, page {r['page']}")  # fmt: skip
            profile(p, shapes[number[names[0]]])
            p['bar'] = float(r['thickness_or_diameter_mm'] or 0)
            bored(p, shapes[number[names[0]]], [h for h in holes if h['part'] == names[0] and h['who'] == 'make'])
            if 'out of the middle' in note[names[0]]:
                p['other'].append('it turns round two lines')
            if 'thread' in note[names[0]]:
                p['other'].append('a thread that only its note names')
            for c in check:
                if c['part'].split(' + ')[0] != names[0] or not c['upper_mm']:
                    continue
                m = re.search(r'Ø([\d.]+) ([a-zA-Z]+\d+)', c['what'])
                hit = [q for q in p['outer'] + p['inner'] if m and abs(q['d'] - float(m[1])) < 0.06]
                for q in hit:
                    q['fit'] = dict(fit=m[2], low=float(c['lower_mm']), high=float(c['upper_mm']))
            out.append(p)
    return out


def profile(p, S):
    """Steps from the bodies of a part: rods along one line, and what is cut out of them."""
    f = lambda r, k: float(r[k] or 0)
    rods = [r for r in S if r['what'] == 'add']
    k = max(range(3), key=lambda k: abs(f(rods[0], 'xyz'[k] + '1') - f(rods[0], 'xyz'[k] + '0')) if rods[0]['shape'] == 'rod' else 0)  # fmt: skip
    i, j = [q for q in range(3) if q != k]
    line_ = tuple(f(rods[0], 'xyz'[q] + '0') for q in (i, j))
    on = lambda r: r['shape'] == 'rod' and all(abs(f(r, 'xyz'[q] + e) - w) < NEAR for q, w in zip((i, j), line_) for e in '01')  # fmt: skip
    if not all(on(r) for r in rods):
        p['other'].append('more than one line to turn round')
        p['long'] = 0.0
        return
    ends = [sorted((f(r, 'xyz'[k] + '0'), f(r, 'xyz'[k] + '1'))) for r in rods]
    zero = min(a for a, _ in ends)
    p['long'] = round(max(b for _, b in ends) - zero, 3)
    p['widest'] = 2 * max(f(r, 'r') for r in rods)
    step = lambda a, b, d: dict(a=round(a - zero, 3), b=round(b - zero, 3), d=round(2 * d, 3), fit=None, thread='', what=f'Ø{2 * d:g}', note='')  # fmt: skip
    for r, (a, b) in zip(rods, ends):
        p['outer'].append(step(a, b, f(r, 'r')))
        if f(r, 'inner'):
            p['inner'].append(step(a, b, f(r, 'inner')))
    for r in S:
        if r['what'] == 'add':
            continue
        if not on(r):
            p['other'].append('a flat, a slot or a cross hole')
            continue
        a, b = sorted((f(r, 'xyz'[k] + '0'), f(r, 'xyz'[k] + '1')))
        p['inner'].append(step(max(a, zero), min(b, zero + p['long']), f(r, 'r')))
    p['other'] = sorted(set(p['other']))


def bored(p, S, holes):
    """Bores and threads in the line of a part of a cell. Their places count from its lowest corner."""
    if not p['long']:
        return
    f = lambda r, k: float(r[k] or 0)
    rods = [r for r in S if r['what'] == 'add']
    k = next(k for k in range(3) if abs(f(rods[0], 'xyz'[k] + '1') - f(rods[0], 'xyz'[k] + '0')) > NEAR)
    mid = p['widest'] / 2
    beside = 0
    for h in holes:
        way, deep, d = h['way'], float(h['depth']), float(h['dia'])
        if way[1] != 'xyz'[k] or any(abs(f(h, 'xyz'[i]) - mid) > NEAR for i in range(3) if i != k):
            beside += 1
            continue
        a = f(h, 'xyz'[k])
        b = a + deep * (1 if way[0] == '+' else -1)
        q = dict(a=round(min(a, b), 3), b=round(max(a, b), 3), d=d, fit=None, thread='', what=f'Ø{d:g}', note='')
        if h['kind'] == 'thread':
            q |= dict(thread=h['thread'], long=float(h['thread_mm']), what=f"{h['thread']} inside")
        p['inner'].append(q)
    if beside:
        p['other'].append(f'{beside} hole{"s" * (beside > 1)} beside the middle or across')


def tidy(p):
    """Steps in order, equal neighbours joined. Outside the thickest body counts in each place, inside the widest hole."""
    L = p['long']
    for side in ('outer', 'inner'):
        S = p[side]
        cuts = sorted({round(min(max(v, 0.0), L), 3) for q in S for v in (q['a'], q['b'])})
        out = []
        for a, b in zip(cuts, cuts[1:]):
            on = [q for q in S if q['a'] <= a + NEAR and q['b'] >= b - NEAR]
            if b - a < NEAR or not on:
                continue
            q = max(on, key=lambda q: (q['d'], q['note'] == 'cone'))
            last = out[-1] if out else None
            same = last and abs(last['b'] - a) < NEAR and abs(last['d'] - q['d']) < 0.001 and all(last.get(k) == q.get(k) for k in ('fit', 'thread', 'note', 'stock'))  # fmt: skip
            if same and q['note'] != 'cone':
                out[-1] = last | dict(b=b)
            else:
                out.append(q | dict(a=a, b=b))
        p[side] = out
    at = 0.0
    for q in [*p['outer'], dict(a=L, b=L)]:
        if abs(q['a'] - at) > NEAR:
            p['other'].append(f'the outside is not known from {at:g} to {q["a"]:g}')
        at = q['b']
    p['d'] = max((q['d'] for q in p['outer']), default=0.0)
    return p


def first_line():
    """Which parts the first line needs, and how many."""
    n, steps = Counter(), {r['part'] for r in rows('Parts/lathe.csv')}
    for r in rows('FirstLine/Making/parts.csv'):
        if r['turned']:  # the sheets of the machines have steps for a lathe under this name, the cut list writes the others with a space
            n[r['part'] if r['part'] in steps else re.sub(r'_(\d+\w?)$', r' \1', r['part'])] += int(r['pieces'])
    done = set(n)
    for r in rows('FirstLine/Making/cut_list.csv'):
        if 'round' not in r['form'] and 'tube' not in r['form']:
            continue
        names = r['for'].split('; ')
        own = [w for w in names if w not in done and re.search(r' \d+\w?$', w)]
        many = int(r['pieces']) - sum(1 for w in names if w not in own)
        for i in range(many if own else 0):
            n[own[i % len(own)]] += 1
    return n


def everything():
    first = first_line()
    out = [tidy(p) for p in (*drawn(), *of_machines(), *of_cells())]
    for p in out:
        p['now'] = first.pop(p['name'], 0)
    if first:
        raise ValueError(f'parts of the first line that no source knows: {list(first)[:5]}. Old lists? Run src/firstline.py first')
    return out


if __name__ == '__main__':
    P = everything()
    print(len(P), 'kinds,', sum(p['pieces'] for p in P), 'pieces, first line', sum(p['now'] for p in P))
    for s in ('drawing', 'machine', 'cell'):
        print(s, sum(p['source'] == s for p in P), 'kinds,', sum(p['pieces'] for p in P if p['source'] == s), 'pieces, first line', sum(p['now'] for p in P if p['source'] == s))  # fmt: skip
