"""How the jobs of the four cells are put together from played moves, and the list of work of each cell.

A job is a short description (spec): the played list, which rows of it, and what differs from job to job. The records on the disk keep only that.
rows() makes the played rows again from it, always the same, so that a job can go on after the program was started anew.
"""

import csv, json, math, pathlib, re, collections as C

H = pathlib.Path(__file__).resolve().parent
OTHER = {'alu': 'steel', 'steel': 'alu'}


def params(q, spec):
    """All values that the texts and numbers of steps.csv may name."""
    p = dict(spec.get('par', {}))
    v = q['values']
    cell = q['cell']
    metal = 'steel' if p.get('metal') == 'steel' else 'alu'
    p.update(metal=metal, steel=metal == 'steel')
    if cell == 'Gauge':
        p.setdefault('part', spec['list'])
        p.setdefault('first', True)
        p.setdefault('tol', 0.02)
        p.update(code=1 if metal == 'alu' else 2, other=2 if metal == 'alu' else 1)
        p.update(rpm=v[f'rpm_{metal}'], feed=v[f'feed_{metal}'], brush_s=v['brush_s'] * (v['brush_steel_x'] if metal == 'steel' else 1))  # fmt: skip
    if cell == 'Lathe':
        grind = not spec['list'].startswith('short part')
        p.update(code=1 if grind else 2, other=2 if grind else 1)
        ways = spec['list'].startswith('ways')
        d = 'worn wheel' in spec['list'] and v['wheel_worn_mm'] or v['wheel_mm']
        p.setdefault('wheel', 'small wheel' if ways else 'large wheel')
        p.setdefault('holder', 'the beam' if ways else 'the slim holder')
        p.setdefault('work', 'the work')
        p.setdefault('wheel_change', True)
        p['wheel_rpm'] = v['small_rpm'] if ways else round(v['wheel_ms'] * 60000 / math.pi / d)
        w, lead = p.get('d', 10.0), p.get('lead', 5.0)
        p['grind_feed'] = round(v['work_ms'] * 1000 / (math.pi * w) * lead, 3)
        p['turn_feed'] = round(v['feed_mm'] * v['speed_alu'] * 1000 / 60 / math.pi / p.get('d', 20.0), 3)
    if cell == 'Mill':
        p.update(code=1 if metal == 'alu' else 2, other=2 if metal == 'alu' else 1)
        p.setdefault('pallet', 'the next pallet')
        p.setdefault('rpm', 12000 if metal == 'alu' else 6000)
    if cell == 'Motors':
        p.setdefault('motor', spec['list'].split(',')[0])
        p.setdefault('powder', True)
        for k in ('cure_s', 'glue_s', 'test_s'):
            p.setdefault(k, v[k])
        p.setdefault('bond_s', v['bond_hold_s'])
        p.setdefault('grind_turns', 10)
        p.setdefault('grind_s', 8)
    return p


# --- the rows of a job ---
def rows(q, unit, spec):
    f = dict(Mill=mill, Lathe=lathe, Motors=motors).get(q['cell'])
    out = f(q, unit, spec) if f else None
    if out is not None:
        return out
    L = [r for r in q['lists'][spec['list']] if r[7] == unit]
    return L + home(q, unit, spec['list'])


def home(q, unit, name):
    return [[0, 'home', 'way home', dict(to), '', '', '', unit] for job, to in q['links'] if name not in q['played'] or re.fullmatch(job, name)]  # fmt: skip


def lathe(q, unit, spec):
    """Real screws need hundreds of passes: the two played ones are repeated, each a little deeper, and the bar turns by the lead."""
    n = spec.get('par', {}).get('passes')
    L = [list(r) for r in q['lists'][spec['list']]]
    if not n:
        return freed(L + home(q, unit, spec['list']))
    n = int(n)
    out, i = [], 0
    lead = spec['par'].get('lead')
    while i < len(L):
        r = L[i]
        if r[2] in ('thread', 'along the way') and (r[2] != 'thread' or len(r[3]) == 1):
            one = 4 if r[2] == 'thread' else 2
            loop = L[i : i + one]
            m = 1
            while [x[2:4] for x in L[i + m * one : i + (m + 1) * one]] == [x[2:4] for x in loop]:
                m += 1
            if r[2] == 'thread':
                X, a, b = 'Lathe/X', L[i - 1], r[3]['Lathe/X']
                start = next(x[3][X] for x in reversed(L[:i]) if X in x[3])
                far = abs(loop[1][3]['Lathe/Z'] - loop[3][3]['Lathe/Z'])
                for k in range(n):
                    one_ = [[*x[:3], dict(x[3]), *x[4:]] for x in loop]
                    one_[0][3][X] = round(b * (k + 1) / n, 4)
                    if lead:
                        one_[1][3]['Lathe/C'] = round(360.0 * far / lead, 3)
                    out += one_
            else:
                out += [list(x) for _ in range(n) for x in loop]
            i += m * one
            continue
        out.append(r)
        i += 1
    return freed(out + home(q, unit, spec['list']))


def freed(L):
    """A person can take the work out only when the centre is back, and some lists end with the centre in the work."""
    i = next((i for i, r in enumerate(L) if r[2].startswith('taken out')), None)
    tail = [k for k, r in enumerate(L) if 'Lathe/Tail' in r[3] and (i is None or k > i)]
    if i is None or not tail or [r for r in L[:i] if 'Lathe/Tail' in r[3]][-1][3]['Lathe/Tail'] == 0:
        return L
    return L[:i] + L[i + 1 : tail[0] + 1] + [L[i]] + L[tail[0] + 1 :]


def blocks(q):
    """The played lists of the mill cut into pieces: each shelf to the hatch, onto the table and back, each cutter from its place in the disc and back."""
    if 'blocks' in q:
        return q['blocks']
    out = dict(hatch={}, fetch={}, store={}, tool={}, place=[])
    for name in q['played']:
        L = q['lists'][name]
        hatch, start = [], None
        shelf = 0
        for i, r in enumerate(L):
            if r[1] == 'hatch':
                hatch.append(r)
                if r[2] == 'hatch closes':
                    out['hatch'].setdefault(len([k for k in out['hatch']]) if name == q['played'][0] else 9, hatch)
                    hatch = []
            if r[2] == 'table away, spindle to the disc' or r[1] == 'swap' and start and L[start][1] == 'change':
                if start is not None and L[start][2] == 'table away, spindle to the disc':
                    t = next(x[5] for x in L[start:i] if x[2] == 'spindle clamps')
                    out['tool'].setdefault(t.removeprefix('tool '), L[start:i])
                    if len(out['place']) < 16:
                        out['place'].append(L[start][3]['Mill/Disc'])
                start = i
            if r[1] == 'swap' and (i == 0 or L[i - 1][1] != 'swap' or L[i - 1][2] == 'arm back'):
                start = i
            if r[1] == 'swap' and r[2] in ('clamped', 'arm back'):
                out['fetch' if r[2] == 'clamped' else 'store'].setdefault(shelf, L[start : i + 1])
                shelf += r[2] == 'arm back'
                start = i + 1 if r[2] == 'clamped' else None
    out['hatch'].pop(9, None)
    q['blocks'] = out
    return out


def mill(q, unit, spec):
    """One pallet: in through the hatch, onto the table, one cutter after the other, back. Cutters stand in the disc in the order of the list."""
    p = spec.get('par', {})
    if 'cutters' not in p:
        return None
    B, out = blocks(q), []
    s = p.get('shelf', 0)
    out += B['hatch'][s] + B['fetch'][s]
    for k, c in enumerate(p['cutters']):
        T = [[*r[:3], dict(r[3]), *r[4:]] for r in B['tool'][c]]
        by = B['place'][k] - T[0][3]['Mill/Disc']
        for r in T:
            if 'Mill/Disc' in r[3]:
                r[3]['Mill/Disc'] = round(r[3]['Mill/Disc'] + by, 3)
        at = [i for i, r in enumerate(T) if r[1] == 'mill']
        way = cutting(q, spec, c, T[at[0] : at[-1] + 1])
        if way:
            T[at[0] + 1 : at[-1] + 1] = [[T[at[0]][0], 'mill', 'cuts', way['to'], '', '', '', unit, way]]
        if p.get('check_again', True) and c != 'P':
            T = again(T)
        out += T
    out += B['store'][s]
    return out + home(q, unit, q['played'][0])


def again(T):
    """After its work every cutter goes over the setter once more: a broken one is found before the next cutter works in its chips."""
    i = next(i for i, r in enumerate(T) if r[2] == 'beside the disc')
    a = next(i for i, r in enumerate(T) if r[1] == 'measure')
    return T[: i + 1] + T[a : a + 3] + [T[i]] + T[i + 1 :]


def cutting(q, spec, cutter, played):
    """The way of the cutter from the milling programs of this pallet. '' if there is none: then the played envelope is run."""
    prog = spec['par'].get('nc')
    if not prog:
        return None
    import cells, track

    folder, names = pathlib.Path(prog), spec['par'].get('programs', [])
    lo, hi = room(q, played)
    P, F = [], []
    top = hi['Mill/Z']
    for t in names:
        f, _, at = t.partition('@')
        x0, y0 = (float(v) for v in (at or '0,0').split(',')[:2])
        for block in gcode(folder / f):
            if block['tool'] != cutter:
                continue
            for x, y, z, feed in block['way']:
                P.append((lo['Mill/X'] + x0 + x, hi['Mill/Y'] - y0 - y, spec['par'].get('table', lo['Mill/Z']) + z))
                F.append(feed or q['values']['fast'])
    if not P:
        return None
    first, last = played[0][3], {}
    for r in played:
        last |= r[3]
    a = (first['Mill/X'], first['Mill/Y'], top)
    b = (last['Mill/X'], last['Mill/Y'], top)
    pts = [a, (*P[0][:2], top), *P, (*P[-1][:2], top), b]
    feeds = [q['values']['fast'] / 2] * 2 + F[1:] + [q['values']['fast'] / 2] * 2
    names = ['Mill/X', 'Mill/Y', 'Mill/Z']
    for p in pts:
        if not cells.inside(dict(zip(names, p)), [(lo, hi)]):
            raise ValueError(f"{cutter}: the program goes to {', '.join(f'{v:.1f}' for v in p)}, outside of the room that was played")
    feeds = [min(f, q['values']['feed_max'], q['values']['fast']) for f in feeds]
    w = dict(names=names, points=pts, feeds=feeds, accel=q['values']['accel'] / 2, corner=q['values']['corner'])
    w['to'] = dict(zip(names, b))
    track.Track(w['names'], w['points'], w['feeds'], w['accel'], w['corner'])  # refuses a way it cannot run
    return w


def room(q, played):
    """The smallest box round all played places of one cutter."""
    at, P = {}, []
    for r in played:
        at |= {n: v for n, v in r[3].items() if n in ('Mill/X', 'Mill/Y', 'Mill/Z')}
        if len(at) == 3:
            P.append(dict(at))
    P[0] = P[0] | {'Mill/Z': 87.0}
    return {n: min(p[n] for p in P) for n in P[0]}, {n: max(p[n] for p in P) for n in P[0]}


def gcode(path):
    """Blocks of one tool each: straight pieces, full arcs as short pieces, drilling as down and up. Only what our own programs use, anything else is refused."""
    out, at, mode, feed, last, arc = [], dict(X=0.0, Y=0.0, Z=5.0), 0, 0.0, None, None
    for n, l in enumerate(pathlib.Path(path).read_text(encoding='utf-8').splitlines(), 1):
        l = re.sub(r'\(.*?\)|;.*', '', l).strip().upper()
        W = re.findall(r'([A-Z])\s*(-?[\d.]+)', l)
        if not W or l.startswith('%'):
            continue
        D = {k: float(v) for k, v in W if k not in 'GM'}
        G = [float(v) for k, v in W if k == 'G']
        M = [int(float(v)) for k, v in W if k == 'M']
        if 'T' in re.findall('[A-Z]', l) or 6 in M:
            t = re.search(r'T(\d+)', l)
            out.append(dict(tool=t and 'T' + t[1], way=[]))
        for g in G:
            if g in (0, 1, 2, 3, 80, 81, 83):
                mode = int(g)
            elif g not in (17, 21, 40, 49, 54, 90, 94, 91, 28, 43):
                raise ValueError(f'{path}: line {n}: G{g:g} is not known')
        if 91 in G or 28 in G:
            continue
        feed = D.get('F', feed * 60) / 60
        new = at | {k: D[k] for k in 'XYZ' if k in D}
        if not out or not any(k in D for k in 'XYZ'):
            continue
        way = out[-1]['way']
        if mode in (0, 1):
            way.append((new['X'], new['Y'], new['Z'], feed if mode else 0.0))
        elif mode in (2, 3):
            cx, cy = at['X'] + D.get('I', 0.0), at['Y'] + D.get('J', 0.0)
            r, a0 = math.hypot(at['X'] - cx, at['Y'] - cy), math.atan2(at['Y'] - cy, at['X'] - cx)
            a1 = math.atan2(new['Y'] - cy, new['X'] - cx)
            turn = (a1 - a0) % (2 * math.pi) or 2 * math.pi
            turn = turn if mode == 3 else turn - 2 * math.pi or -2 * math.pi
            k = max(8, int(abs(turn) * r / 1.0))
            way += [(cx + r * math.cos(a0 + turn * i / k), cy + r * math.sin(a0 + turn * i / k), at['Z'] + (new['Z'] - at['Z']) * i / k, feed) for i in range(1, k + 1)]  # fmt: skip
        else:
            up = D.get('R', at['Z'])
            way += [(new['X'], new['Y'], up, 0.0), (new['X'], new['Y'], new['Z'], feed), (new['X'], new['Y'], up, 0.0)]
            new['Z'] = up
        at = new
    names = {}
    for l in pathlib.Path(path).read_text(encoding='utf-8').splitlines():
        m = re.match(r'\(\s*(T\d+)\s+([A-Z][\w.]*)', l)
        if m:
            names[m[1]] = m[2]
    for b in out:
        b['tool'] = names.get(b['tool'], b['tool'])
    return out


def motors(q, unit, spec):
    """One piece of the played list, from row a to row b. More than one sheet: the played pair is repeated and the stack grows."""
    if 'rows' not in spec:
        return None
    a, b = spec['rows']
    L = [r for r in q['lists'][spec['list']][a:b] if r[7] == unit]
    if spec.get('route'):
        L = [[0, 'way', 'along played ways', dict(p), '', '', '', unit] for p in spec['route']] + L
    n = spec.get('par', {}).get('sheets', 0)
    i = next((i for i, r in enumerate(L) if r[2] == 'head over the strip'), None)
    if unit == 'cut' and n and i is not None:
        j = next(i for i, r in enumerate(L) if r[2] == 'stacker back over the strip')
        e = max(i for i, r in enumerate(L[:j]) if r[2] == 'strip moves on')
        loop, out = L[i - 1 : e + 1], L[: i - 1]
        thick = q['values']['sheet']
        for k in range(n):
            for r in loop:
                r = [*r[:3], dict(r[3]), *r[4:]]
                if r[2].startswith('sheet down'):
                    r[3]['cut/Stacker lift'] = round(r[3]['cut/Stacker lift'] - k * thick, 3)
                out.append(r)
        L = out + L[e + 1 :]
    return L


def rooms(q, unit, spec):
    """Boxes in which a job may move freely because the played list went round them."""
    import cells

    out = []
    L = q['lists'].get(spec['list'], ())
    A = [n for n, a in q['units'][unit].items() if not a.get('round') and not a.get('feed')]
    if q['cell'] == 'Lathe' and spec.get('par', {}).get('passes'):
        at, box = dict.fromkeys(A, 0.0), []
        for i, r in enumerate(L):
            new = at | {n: v for n, v in r[3].items() if n in A}
            if r[2] in ('thread', 'along the way') or r[2] == 'back' and L[i - 1][2] in ('thread', 'along the way', 'back') and box:
                box += [at, new]
            elif box:
                out.append(box)
                box = []
            at = new
        out = [({n: min(p[n] for p in b) for n in A}, {n: max(p[n] for p in b) for n in A}) for b in out]
    if q['cell'] == 'Mill':
        B = blocks(q)
        for T in B['tool'].values():
            out.append(room(q, [r for r in T if r[1] == 'mill']))
    return out


# --- the list of work ---
WORD = dict(waits='waits', runs='runs', done='done', scrap='scrap', refused='cannot be made yet', stopped='stopped')


class Shop:
    """The list of work of one cell, on the disk like the list of the line. Counts pieces, scrap and time."""

    def __init__(s, cell, path=None):
        s.cell = cell
        s.path = pathlib.Path(path) if path else None
        s.L = []
        s.now = 0.0
        if s.path and s.path.exists():
            for l in s.path.read_text(encoding='utf-8').splitlines():
                try:
                    r = json.loads(l)
                except ValueError:
                    continue  # a line cut short by a power cut
                if r['nr'] < len(s.L):
                    s.L[r['nr']].update(r)
                else:
                    s.L.append(r)

    def keep(s, r):
        if s.path:
            with open(s.path, 'a', encoding='utf-8', newline='\n') as f:
                f.write(json.dumps(r) + '\n')

    def add(s, name, spec, minutes=0.0):
        """'' or why this job cannot be made."""
        why = s.fits(spec)
        r = dict(nr=len(s.L), name=name, spec=spec, state='refused' if why else 'waits', why=why, minutes=minutes, seconds=0.0)
        s.L.append(r)
        s.keep(r)
        return why

    def fits(s, spec):
        """Only what was played on the computer, or lies between two played lists, may run."""
        import cells

        q = s.cell.q
        if spec['list'] not in q['lists'] and not (spec['list'] == 'mill' and spec['par'].get('cutters')):
            return 'its moves have not gone through the collision check yet'
        if spec['list'] in q['lists'] and spec['list'] not in q['played']:
            why = cells.between(q, spec['list'])
            if why:
                return why
        try:
            for u in s.cell.m:
                if q['cell'] != 'Motors':
                    cells.make(q, u, spec)
        except (ValueError, KeyError, OSError, StopIteration, IndexError) as e:
            return f'{type(e).__name__}: {e}'
        return ''

    def first_line(s):
        """All work that the first line needs from this cell, cells/<Cell>.json."""
        n = C.Counter()
        for name, key, par, minutes, _ in s.cell.q['work']:
            par = {k: v for k, v in par.items() if k != 'programs'} | ({'pallet': name} if s.cell.name == 'Mill' else {})
            n[bool(s.add(name, dict(list=key or name, par=par), minutes))] += 1
        return dict(can=n[False], cannot=n[True])

    def state(s, r, state, why=''):
        r.update(state=state, why=why)
        s.keep({k: r[k] for k in ('nr', 'state', 'why', 'seconds')} | ({'results': r['results']} if r.get('results') else {}))

    def next(s, *states):
        return next((r for r in s.L if r['state'] in (states or ('waits',))), None)

    def count(s):
        n = C.Counter(r['state'] for r in s.L)
        return dict(
            pieces=n['done'],
            scrap=n['scrap'],
            left=n['waits'] + n['runs'],
            refused=n['refused'],
            hours=round(sum(r['seconds'] for r in s.L) / 3600, 2),
            planned_h=round(sum(r['minutes'] for r in s.L if r['state'] == 'waits') / 60, 1),
        )
