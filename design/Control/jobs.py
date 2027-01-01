"""How the jobs of the four cells are put together from played moves.

A job is a short description (spec): the played list, which rows of it, and what differs from job to job. The records on the disk keep only that.
rows() makes the played rows again from it, always the same, so that a job can go on after the program was started anew.
"""

import math, pathlib, re
import disc, ends, longbed
import neighbours as nb
import probing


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
        p['jaws'] = 'narrow' if q['lists'].narrow(spec['list']) else 'wide'
        p.update(code=1 if metal == 'alu' else 2, other=2 if metal == 'alu' else 1)
        p.update(rpm=v[f'rpm_{metal}'], feed=v[f'feed_{metal}'], brush_s=v['brush_s'] * (v['brush_steel_x'] if metal == 'steel' else 1))  # fmt: skip
    if cell == 'Lathe':
        turned = spec['list'].startswith(
            ('short part', 'turned ')
        )  # bars. The rest is ground, and that is always steel
        code = 2 if turned and (metal != 'steel' or spec['list'].startswith('short part')) else 1
        p.update(code=code, other=3 - code)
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
    if cell == 'LongMill':
        p = longbed.params(q, spec, p)
    if cell == 'Axis':
        p.setdefault('place', 1)  # of the table, where this tray goes
        p.setdefault('out', 0)  # where a finished one lies that has to go. 0: none
        p.update(
            out=int(spec['list'][-1]) if spec['list'].startswith('tray of') else p['out'] or 0,
            kind=spec['list'].split(', place')[0],
        )
        p.setdefault('lead', 5.0)
    if cell == 'Lift':
        p.setdefault('trip', 'both')
        p['lay'] = '. ' + p['lay'] if p.get('lay') else ''  # what a person sets on this tray
        p.update(loaded=p['trip'] != 'down', empty=p['trip'] == 'down')
    if cell == 'Motors':
        p.setdefault('motor', spec['list'].split(',')[0])
        p.setdefault('powder', True)
        for k in ('cure_s', 'glue_s', 'test_s'):
            p.setdefault(k, v[k])
        p.setdefault('bond_s', v['bond_hold_s'])
        need = q.get('cools', {}).get(spec['list'], v['cool_s'])
        if p.setdefault('cool_s', need) < need:
            raise ValueError(f"the stator comes from the oven with {v['bond_C']:g} °C and needs {need / 60:.0f} minutes on the cooling block until it is cold, this job gives it {p['cool_s'] / 60:.0f}")  # fmt: skip
        hot = q.get('hots', {}).get(spec['list'], v['hot_s'])
        if p.setdefault('hot_s', hot) < hot:
            raise ValueError(f"a stator on the cooling block is hotter than {v['touch_C']:g} °C for {hot / 60:.0f} minutes, and this job lets a person in after {p['hot_s'] / 60:.0f}")  # fmt: skip
        p.setdefault('grind_turns', 10)
        p.setdefault('grind_s', 8)
    return p


# --- the rows of a job ---
def rows(q, unit, spec):
    if spec.get('home'):
        return [[0, 'home', 'way home', dict(p), '', '', '', unit] for p in spec['route']]
    f = dict(Mill=mill, LongMill=longmill, Lathe=lathe, Motors=motors, Lift=lift, Axis=axis).get(q['cell'])
    out = f(q, unit, spec) if f else None
    if out is not None:
        return out
    L = [r for r in q['lists'][spec['list']] if r[7] == unit]
    return L + home(q, unit, spec['list'])


def home(q, unit, name):
    return [[0, 'home', 'way home', dict(to), '', '', '', unit] for job, to in q['links'] if linked(q, job, name)]


def linked(q, job, name):
    """Does this line of links.csv belong to the list? A list that was not played goes home like all others. One of a turned part ends at home by itself."""
    return name not in q.get('turned', ()) and (name not in q['played'] or bool(re.fullmatch(job, name)))


def lift(q, unit, spec):
    """The played list brings one tray up and another one down. A trip for one of them leaves the other half out: less stands on the strips, and the way is the same."""
    L, trip = q['lists'][spec['list']], spec.get('par', {}).get('trip', 'both')
    k = next(i for i, r in enumerate(L) if r[2] == 'waits at the cell')
    if trip == 'up':
        L = L[: k + 1]
    elif trip == 'down':
        up = next(i for i, r in enumerate(L) if r[2] == 'goes up')
        L = [L[0], L[up], *L[k:]]
    elif trip != 'both':
        raise ValueError(f'the lift knows no trip {trip}')
    return L + home(q, unit, spec['list'])


OUT = 'finished tray to the lift'  # here begins the way out in the lists of design/Axis/src/lists.py


def of(q, name):
    """The played lists that a job may use: its own, and in the axis cell those that fetch a tray and bring one back, in the long mill those for this height of blanks."""
    if q['cell'] == 'LongMill':
        return longbed.of(q, name)
    return [name, *(n for n in q['lists'] if n.startswith('tray of') and n != name)] if q['cell'] == 'Axis' else [name]


def axis(q, unit, spec):
    """A tray comes in, a finished one goes out from the other place, then the cell works. par: place, out, fetch (False: the tray lies there already)."""
    par, name = spec.get('par', {}), spec['list']
    p, o = par.get('place', 1), par.get('out') or 0
    if name.endswith(', place 2') != (p == 2) and not name.startswith('tray of'):
        raise ValueError(f'{name} is not the list for place {p}')
    if o == p and par.get('fetch', True) and not name.startswith('tray of'):
        raise ValueError(f'place {p} is not empty')
    L = []
    if name.startswith('tray of'):  # only the finished tray goes out
        o = int(name[-1])
    elif par.get('fetch', True):
        T = q['lists'][f'tray of place {p}']
        L += T[: next(i for i, r in enumerate(T) if r[2] == 'carriage to the hook') + 1]
    if o:
        T = q['lists'][f'tray of place {o}']
        L = L or [r for r in T if r[2] in ('home', 'table to the lift', 'carriage to the hook')]  # nothing came in
        L += T[next(i for i, r in enumerate(T) if r[2] == OUT) :]
    if not name.startswith('tray of'):
        L += q['lists'][name]
    return [[i + 1, *r[1:]] for i, r in enumerate(L)] + home(q, unit, name)


def lathe(q, unit, spec):
    """Real screws need hundreds of passes: the two played ones are repeated, each a little deeper, and the bar turns by the lead."""
    if spec['list'] in q.get('turned', ()):
        return q['lists'][spec['list']]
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
    out = dict(hatch=[], fetch=[], store=[], tool={}, place=[])
    MARK = {'shelf to the hatch': 'hatch', 'table to the store': 'swap', 'table away, spindle to the disc': 'tool'}
    for name in q['played']:
        L = q['lists'][name]
        at = [i for i, r in enumerate(L) if r[2] in MARK] + [len(L)]
        for a, b in zip(at, at[1:]):
            B, k = L[a:b], MARK[L[a][2]]
            if k == 'swap':
                k = 'fetch' if B[-1][2] == 'clamped' else 'store'
            if k == 'tool':
                t = next(r[5] for r in B if r[2] == 'spindle clamps' and r[4] == 'gone')
                out['tool'].setdefault(t.removeprefix('tool '), B)
                if len(out['place']) < 16:
                    out['place'].append(B[0][3]['Mill/Disc'])
            elif len(out[k]) < 3:
                out[k].append(B)
    q['blocks'] = out
    return out


def mill(q, unit, spec):
    """One filling of the store, up to three pallets: in through the hatch, onto the table, one cutter after the other, back.

    The three belong together because the shelves were played in this order. Before a pallet a person changes cutters in the disc when it needs others, see disc.py. The new ones are
    measured at once, while that person still stands there.
    """
    p = spec.get('par', {})
    if 'pallets' not in p:
        return None
    B, out = blocks(q), []
    if len(p['pallets']) > 3:
        raise ValueError('the store has three shelves')
    for one in p['pallets'][1:]:
        if one.get('tall'):
            raise ValueError(
                f"{one['name']} carries high blanks: nothing may lie on the shelf above it, so it has to be the first of its job"
            )
    for k, L in enumerate(
        B['hatch']
    ):  # the shelves go up to the top one as in the played list, a person comes only where a pallet is missing
        if k < len(p['pallets']):
            out += [r + [None, dict(pallet=p['pallets'][k]['name'])] for r in L]
        else:
            out += L[:1]

    for one in p['pallets']:
        if not one.get('dry') and (one.get('order') or one['cutters'])[:1] != [disc.PROBE]:
            raise ValueError(f"{one['name']}: the probe has to find its blanks before anything cuts")

    v = q['values']
    h = v['wear_h_steel' if p.get('metal') == 'steel' else 'wear_h_soft']
    try:
        parts = [disc.stages(one | dict(order=[c for c, _ in turns(q, one)])) for one in p['pallets']]
        stand = iter(disc.fill([s for L in parts for s in L], p.get('disc'), p.get('worn'), h, disc.often(q)))
    except ValueError as e:
        raise ValueError(f"{', '.join(one['name'] for one in p['pallets'])}: {e}")

    def tool(c, k):
        T = [[*r[:3], dict(r[3]), *r[4:]] for r in B['tool'][disc.kind(c)]]
        by = B['place'][k - 1] - T[0][3]['Mill/Disc']
        for r in T:
            if 'Mill/Disc' in r[3]:
                r[3]['Mill/Disc'] = round(r[3]['Mill/Disc'] + by, 3)
        return T

    for s, one in enumerate(p['pallets']):
        work = iter(turns(q, one))
        for n, part in enumerate(parts[s]):
            at_, new, now = next(stand)
            if new:  # before the pallet comes, or in the middle of it where the boring head gets another size
                do = disc.say('Mill', new, p.get('disc') or s or n)
                fresh = [c for *_, c, f in new if f]
                out.append([0, 'change', 'cutters changed', {}, '', '', '', unit, None, dict(do=do, now=now, fresh=fresh)])  # fmt: skip
            if not n:
                out += B['fetch'][s]
            for k, _, c, _ in new:
                out += [[*r, *[None] * (9 - len(r)), dict(cutter=c, pallet=one['name'])] for r in tool(c, k) if r[1] != 'mill']  # fmt: skip
            for _ in part['order']:
                c, own = next(work)
                T = tool(c, at_[c])
                at = [i for i, r in enumerate(T) if r[1] == 'mill']
                if c == disc.PROBE:
                    T[at[0] : at[-1] + 1] = [[T[at[0]][0], *r] for r in found_first(q, one, T, at)]
                    out += [[*r[:9], *[None] * (9 - len(r)), dict(cutter=c, pallet=one['name']) | (r[9] if len(r) > 9 else {})] for r in T]  # fmt: skip
                    continue
                way, more = cutting(q, one, c, T[at[0] : at[-1] + 1], blocks=own)
                if way:
                    T[at[0] + 1 : at[-1] + 1] = [[T[at[0]][0], 'mill', 'cuts', way['to'], '', '', '', unit, way]]
                if p.get('check_again', True) and c != disc.PROBE:
                    T = again(T)
                out += [[*r, *[None] * (9 - len(r)), more | dict(cutter=c, pallet=one['name'])] for r in T]
        out += B['store'][s]
    for s in range(len(p['pallets']), 3):
        out += [r for r in B['fetch'][s] if r[2] == 'shelf above the pin']  # home was only tried from the top shelf
    return out + home(q, unit, q['played'][0])


def turns(q, one, unit='Mill'):
    """The cutters of a pallet one after the other, each with its blocks of the programs. A dry run has no programs and takes the order of the list."""
    want = one.get('order') or one['cutters']
    if one.get('dry'):
        return [(c, None) for c in want]
    got = disc.visits([[(b['name'], b['after']) for b in s[2]] for s in all_stand(q, one, unit)])
    if want[:1] == [disc.PROBE]:  # before the first cutter it finds the blanks
        got = [(disc.PROBE, []), *got]
    if [c for c, _ in got] != want:
        raise ValueError(f"{one['name']}: its programs want the cutters {' '.join(c for c, _ in got)}, and the list has {' '.join(want)}")  # fmt: skip
    return got


def all_stand(q, one, unit='Mill'):
    """The blanks of a pallet or load as stands() gives them. Bars whose ends are drilled have no cutter in the disc, their ways come from ends.py."""
    if one.get('stands') == 'end':
        return [(b['f'], None, [], None, b['up'], b['box']) for b in ends.bars(q, one, found, gcode)]
    return [stands(q, one, i, unit) for i in range(len(one['programs']))]


def touching(q, one, unit='Mill', may=None):
    """What the probe has to do on a pallet: [(number of the blank, name of the touch, its places as probing.ends gives them on the pallet, over the board)]."""
    v, out = q['values']['probe'], []
    first, last = (
        p - q['values']['corner_x'] for p in q['units'][unit][f'{unit}/X']['limits']
    )  # the X axis does not come to the right end of every blank
    if len(one.get('touch', ())) != len(one['programs']):
        raise ValueError(
            f"{one['name']}: nobody says where the probe can touch its blanks. Take it from the list of work again"
        )
    along, back, cols = v.get('along', 'u'), q['values'].get('y_way', -1), ('x0', 'x1', 'y0', 'y1', 'top')
    # a bar that is longer than the bed has one end in the hatch
    near, far = (sorted(back * (p - q['values']['corner_y']) for p in q['units'][unit][f'{unit}/Y']['limits']) if along == 'v' else (-9e9, 9e9))  # fmt: skip
    reach = lambda n, s: all(first <= p[0] <= last and near <= p[1] <= far for p in probing.ends(n, s, v['ball']))
    if one.get('stands') == 'end':
        L = []
        for i, b in enumerate(ends.bars(q, one, found, gcode)):
            rows_ = {}
            for n, text in zip(b['f'].split('+'), one['touch'][i].split('+')):
                rows_[n] = {side: dict(zip(cols, t.split(';'))) for side, t in zip(('y0', 'y1'), text.split('|'))}
            ok = lambda n, s, i=i: reach(n, s) and (not may or may(i, n, probing.ends(n, s, v['ball'])))
            L.append((b['f'], ends.spots(b, rows_, v['ball'], v['bar'], ok), 0.0))
    else:
        L = []
        for i in range(len(one['programs'])):
            f, block, _, to, up, _ = stands(q, one, i, unit)
            row, up = dict(zip(cols, one['touch'][i].split(';'))), up - one['thicker'][i]
            ok = lambda n, s, i=i, up=up: reach(n, s) and may(i, n, [(*p[:2], p[2] + up) for p in probing.ends(n, s, v['ball'])])  # fmt: skip
            S = probing.spots(row, (*block[:2], block[2] + one['thicker'][i]), to, v['ball'], v['bar'], along, may and ok)  # fmt: skip
            L.append((f, {n: s for n, s in S.items() if reach(n, s)}, up))
    for i, (f, S, up) in enumerate(L):
        if why := probing.enough(S, along):
            raise ValueError(f"{one['name']}, {f}: {why}, so the probe cannot find this blank")
        out += [(i, n, [(*p[:2], p[2] + up) for p in probing.ends(n, s, v['ball'])]) for n, s in S.items()]
    return out


def around(q, one, unit='Mill'):
    """(all blanks of a pallet or load as all_stand() gives them, what the probe would hit on its slow way to blank i, its touches). On the bed each side of a blank has stops and jaws in
    some places and is free in others, so there only touches count that come to their place."""
    v, stood = q['values'], all_stand(q, one, unit)
    body = nb.cutter(*v['cutters'][disc.PROBE], v['holder'], v['heads'])

    def meets(i, p):
        L = nb.levels([p[0], p[2]])
        hit = nb.meets(L, 0.0, body, [s[5] for j, s in enumerate(stood) if j != i], v['free_side'], v['free_up'])
        return hit + nb.meets(L, 0.0, body, [tuple(k) for k in one.get('bars', ())], v['bar_side'], v['bar_up'])

    free = (lambda i, name, p: not meets(i, p)) if unit == 'LongMill' else None
    return stood, meets, touching(q, one, unit, free)


# the steps that found_first() makes, as rows of a list. build_cells.py looks whether the rules for them fit
BY_PROBE = [[a, b, {'Mill/X': 0.0, 'Mill/Y': 0.0, 'Mill/Z': 0.0}, '', '', '', 'Mill'] for a, b in (('measure', 'touches it with the probe'), ('probe', 'to the corner'), *(('probe', f'touches {n}') for n in probing.NAMES.values()), ('probe', 'away'))]  # fmt: skip


def found_first(q, one, T, at, unit='Mill', deep_room=None):
    """The rows with which the probe finds the blanks of a pallet: once more to the setter, where the probe itself has to say that it is touched, then each touch as one way and a slow part."""
    v, n = q['values'], [f'{unit}/{a}' for a in 'XYZ']
    lo, hi = room(T[at[0] : at[-1] + 1])
    if deep_room:  # as in cutting()
        lo[n[1]], hi[n[1]] = min(lo[n[1]], deep_room[0]), max(hi[n[1]], deep_room[1])
    c = disc.PROBE
    m = next(i for i, r in enumerate(T) if r[1] == 'measure')
    out = [
        ['measure', {'touches it': 'touches it with the probe'}.get(r[2], r[2]), dict(r[3]), '', '', '', unit]
        for r in T[m : m + 3]
    ]
    if one.get('dry'):
        return out + [['probe', r[2], dict(r[3]), '', '', '', unit] for r in T[at[0] : at[-1] + 1]]
    out.append(['probe', T[at[0]][2], dict(T[at[0]][3]), '', '', '', unit])
    zero, top, axes = v['setter_Z'][c] + v['deck'], hi[n[2]], q['units'][unit]
    stood, meets, L = around(q, one, unit)
    over = min(max(s[5][5] for s in stood) + v['free_up'] + probing.START, top - zero)
    back = v.get('y_way', -1)
    place = lambda p: (lo0(v, 'x') + p[0], lo0(v, 'y') + back * p[1], min(zero + p[2], top))  # noqa: E731
    high = max(stood, key=lambda s: s[5][5])
    if high[5][5] > min(v['carriage'], top - zero) - v['free_up']:
        raise ValueError(
            f"{one['name']}, {high[0]}: this blank is {high[5][5]:g} mm high, and with the probe the spindle does not pass over it"
        )
    first = {k: z for r in T[: at[0] + 1] for k, z in r[3].items() if k in n}
    start = first[n[0]], first[n[1]], top
    before = start
    for i, name, (a, b, e) in L:
        f = stood[i][0]
        if hit := meets(i, (a, b, e)):
            part, other, low = max(hit, key=lambda h: h[2])
            raise ValueError(
                f"{one['name']}, {f}: while the probe touches {probing.NAMES[name]}, the {part.lower()} comes {low:g} mm too low beside {other}"
            )
        A, B = place(a), place(b)
        for p in (A, place(e)):
            if (
                any(not lo[k] - 0.01 <= z <= hi[k] + 0.01 for k, z in zip(n[:2], p))
                or p[2] < axes[n[2]]['limits'][0] + ZERO
            ):
                raise ValueError(
                    f"{one['name']}, {f}: the probe goes to x {p[0]:.1f}, y {p[1]:.1f}, z {p[2]:.1f}, outside of the room that was played"
                )
        up = min(zero + over, top)
        pts = [before, (*before[:2], up), (*A[:2], up), A]
        way = dict(
            names=n,
            points=pts,
            feeds=quick(axes, n, pts)[0],
            accel=quick(axes, n, pts)[1],
            corner=v['corner'],
            to=dict(zip(n, A)),
            leave=dict(zip(n, start)),
        )
        way['room'] = [lo | {n[2]: min(before[2], A[2], place(e)[2]) - ZERO}, hi | {n[2]: top}]
        k = max(range(3), key=lambda k: abs(B[k] - A[k]))
        out.append(
            [
                'probe',
                f'touches {probing.NAMES[name]}',
                way['to'],
                '',
                '',
                '',
                unit,
                way,
                dict(
                    blank=i,
                    of=len(stood),
                    side=name,
                    axis=n[k],
                    way=1 if B[k] > A[k] else -1,
                    last=name == [s for j, s, _ in L if j == i][-1],
                    program=f,
                ),
            ]
        )
        before = A
    pts = [before, (*before[:2], top), start]
    way = dict(
        names=n,
        points=pts,
        feeds=quick(axes, n, pts)[0],
        accel=quick(axes, n, pts)[1],
        corner=v['corner'],
        to=dict(zip(n, start)),
        leave=dict(zip(n, start)),
    )
    way['room'] = [lo | {n[2]: before[2] - ZERO}, hi | {n[2]: top}]
    out.append(['probe', 'away', way['to'], '', '', '', unit, way])
    return out


def longmill(q, unit, spec):
    return longbed.rows(q, unit, spec) if longbed.made(spec['list']) else None


def again(T):
    """After its work every cutter goes over the setter once more: a broken one is found before the next cutter works in its chips."""
    i = next(i for i, r in enumerate(T) if r[2] == 'beside the disc')
    a = next(i for i, r in enumerate(T) if r[1] == 'measure')
    M = [[*r[:2], {'touches it': 'touches it again'}.get(r[2], r[2]), *r[3:]] for r in T[a : a + 3]]
    return T[: i + 1] + M + [T[i]] + T[i + 1 :]


def on_pallet(at, block):
    """Where a point of the program comes to on the pallet. at: the corner of the blank, and 90 behind it when it stands turned."""
    x0, y0, *turn = (float(w) for w in at.split(','))
    return (lambda x, y: (x0 + block[1] - y, y0 + x)) if turn else (lambda x, y: (x0 + x, y0 + y))


def stands(q, one, i, unit='Mill'):
    """One blank of a pallet or load: (program, size, blocks of cutters, places of its points, its zero over the board without its height, its box with name and top for the others).
    A blank may be thicker than its program knows, and the more is below. Then the program lies so much higher."""
    v = q['values']
    f, _, at = one['programs'][i].partition('@')
    block, tools = gcode(found(one['nc'], f), v['reach'])
    if unit == 'LongMill':
        to, up = longbed.lies(one['name'], f, at, block, v['pallet_high'])
        up += one.get('up', 0)
        if half := longbed.half(at):
            tools = longbed.halved(f, block, tools, half)
    else:
        to, up = on_pallet(at, block), 0.0
    if len(one.get('thicker', ())) != len(one['programs']):
        raise ValueError(f"{one['name']}: nobody says how thick its blanks are. Take it from the list of work again")
    up += one['thicker'][i]
    (x0, y0), (x1, y1) = to(0.0, 0.0), to(block[0], block[1])
    return f, block, tools, to, up, (f, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), up + block[2])


def along_top(one, i, b, block):
    """1: the heights of this block of a program count from the upper face of its blank, where the probe has found it, like a person sets a mill. 0: they count from the board.
    That is so where the program first faces the blank off, and where it cuts through: a plate may be 0.4 mm thicker than its name says, and a skin would stay below.
    """
    faced = float(one['touch'][i].split(';')[5]) if 'touch' in one else 0.0
    return int(not faced and min(p[2] for p in b['way']) > 0.5 - block[2] - one['thicker'][i])


def cutting(q, one, cutter, played, unit='Mill', deep_room=None, blocks=None):
    """The way of the cutter from the milling programs of this pallet or load, and its speed. A dry run has none: then the played envelope is run.
    blocks: which (program, block) of the pallet it does now, or all of this cutter. deep_room: lowest and highest Y of the long mill for any cutter, because only some were played along the whole bed, which looks the same from end to end.
    """
    if one.get('dry'):
        return None, {}
    import track

    v, names = q['values'], [f'{unit}/{n}' for n in 'XYZ']
    lo, hi = room(played)
    if deep_room:
        lo[names[1]], hi[names[1]] = min(lo[names[1]], deep_room[0]), max(hi[names[1]], deep_room[1])
    kind = disc.kind(cutter)
    touch, top = v['setter_Z'][kind], hi[names[2]]
    low_Z, back = q['units'][unit][names[2]]['limits'][0], v.get('y_way', -1)
    # whose: the blank of each point, which may lie a little beside its place, and whether its height goes along with the upper face of this blank or counts from the board
    P, F, S, whose, turns = [], [], set(), [], []
    stood = [stands(q, one, i, unit) for i in range(len(one['programs']))]
    body, travels = nb.cutter(*v['cutters'][kind], v['holder'], v['heads']), top - touch - v['deck']
    # from blank to blank it goes no higher than all that hangs on the spindle needs to pass over the highest of them
    tall = max([s[5][5] for s in stood] + [b[5] for b in one.get('bars', ())])
    over = min(top, touch + v['deck'] + tall + v['free_up'] - min(0.0, *(b[6] for b in body)))
    for i, (f, block, tools, to, up, _) in enumerate(stood):
        deck, own = v['deck'] + up, len(P)
        # clamps of the long mill hold a blank from above. From hole to hole the cutter goes over them, and not only over the blank
        plane = max([PLANE] + [b[5] + v['free_up'] - up - block[2] for b in one.get('bars', ())])
        for k, b in enumerate(tools):
            if cutter not in (b['name'], b['tool']) if blocks is None else (i, k) not in blocks:
                continue
            S.add(b['speed'])
            along = along_top(one, i, b, block)
            deep = max(
                deck + block[2] - b['face'] - v['reach'][kind], deck - v['spoil'] + 1
            )  # not deeper than the flutes, never into the pallet
            way = [(*to(x, y), plane if z_ == PLANE else z_, feed) for x, y, z_, feed in b['way']]
            if b['turns'] and unit != 'LongMill':
                raise ValueError(f"{one['name']}, {f}: this program waits for a turntable, and only the long mill has a socket for one")  # fmt: skip
            for n_, (x, y, z_, feed) in enumerate(way):
                if n_ in b['turns']:  # before this point the table turns
                    turns.append(len(P))
                tip = deck + block[2] + z_
                p = (lo0(v, 'x') + x, lo0(v, 'y') + back * y, min(touch + tip, top))
                if tip < deep - 0.01 or any(not lo[n] - 0.01 <= w <= hi[n] + 0.01 for n, w in zip(names[:2], p)):
                    raise ValueError(
                        f"{one['name']}, {f}: {cutter} goes to x {x:.1f}, y {y:.1f}, z {z_:.1f}, outside of the room that was played"
                    )
                if p[2] < low_Z + ZERO:
                    raise ValueError(f"{one['name']}, {f}: {cutter} is {low_Z + ZERO - p[2]:.1f} mm too short for so thin a blank, because the spindle cannot come lower")  # fmt: skip
                if P and len(P) == own:  # from one blank to the next one above all others
                    high = max(over, P[-1][2], p[2])
                    for w, o in (((*P[-1][:2], high), whose[-1]), ((*p[:2], high), [i, along])):
                        if w != P[-1]:
                            P, F, whose = [*P, w], [*F, 0.0], [*whose, o]
                if P and p == P[-1]:
                    continue
                P.append(p)
                whose.append([i, along])
                F.append(feed)
            turns += [len(P)] * (len(way) in b['turns'])
            way = [(x, y, up + block[2] + z) for x, y, z, _ in way]
            others = [q[5] for j, q in enumerate(stood) if j != i]
            for look in (nb.levels, nb.fine):  # what the quick look finds is looked at again, move by move
                L = look(way)
                hit = nb.meets(L, 0.0, body, others, v['free_side'], v['free_up'])
                hit += nb.meets(L, 0.0, body, [tuple(q) for q in one.get('bars', ())], v['bar_side'], v['bar_up'])
                if not hit:
                    break
            if hit:
                a, other, low = max(hit, key=lambda h: h[2])
                raise ValueError(f"{one['name']}, {f}: while {cutter} cuts, the {a.lower()} comes {low:g} mm too low beside {other}. The blanks do not go together on one table")  # fmt: skip
    high = max(stood, key=lambda q: q[5][5])
    if high[5][5] > min(v['carriage'], travels) - v['free_up'] and P:
        raise ValueError(f"{one['name']}, {high[0]}: this blank is {high[5][5]:g} mm high, and with {cutter} the spindle passes over only {min(v['carriage'], travels) - v['free_up']:g} mm")  # fmt: skip
    if not P:
        raise ValueError(f"{one['name']}: no program uses the cutter {cutter}, but the list of the pallet has it")
    if len(S) > 1 or not v['spindle_rpm_min'] <= max(S) <= v['spindle_rpm_max']:
        raise ValueError(f"{one['name']}, {cutter}: the speeds {sorted(S)} are not the same or not possible")
    at = {}
    for r in played:
        at |= {n: z for n, z in r[3].items() if n in names}
    a = (played[0][3][names[0]], played[0][3][names[1]], top)
    # the disc of the long mill stands at the front and its bridge is slow, so there a cutter ends where it came in. From there the lists go on
    b = a if deep_room else (at[names[0]], at[names[1]], top)
    pts = [a, (*P[0][:2], top), *P, (*P[-1][:2], top), b]
    feeds, accel = quick(q['units'][unit], names, pts, [0, *F, 0, 0])
    low = min(p[2] for p in P)
    w = dict(
        names=names,
        points=pts,
        feeds=feeds,
        accel=accel,
        corner=v['corner'],
        zero=names[2],
        to=dict(zip(names, b)),
    )
    w['room'] = [lo | {names[2]: low - ZERO}, hi | {names[2]: top}]
    w |= dict(turns=[n + 2 for n in turns], asked=[0, *F, 0, 0]) if turns else {}
    if 'touch' in one:  # the way goes along with each blank, as far as the probe found it beside its place
        by, down, lim = v['probe']['shift'], v['probe']['high'], q['units'][unit]
        w |= dict(whose=[None, whose[0], *whose, whose[-1], None], found=one['name'])
        a, b = w['room']
        w['room'] = [
            {n: max(z - (down if n == names[2] else by), lim[n]['limits'][0]) for n, z in a.items()},
            {n: z if n == names[2] else min(z + by, lim[n]['limits'][1]) for n, z in b.items()},
        ]
    track.Track(names, pts, feeds, w['accel'], w['corner'])  # refuses a way it cannot run
    return w, dict(rpm=max(S))


def parted(axes, w):
    """The pieces of a way between which a turntable turns the part (finding F237). For that the cutter goes all the way up. There it stands at the drawn place and not beside it, so that a stop finds a place that both pieces know."""
    turns = w.pop('turns', ())
    if not turns:
        return [w]
    P, F, W = w['points'], w['asked'], w.get('whose') or [None] * len(w['points'])
    up = lambda p: (*p[:2], P[0][2])  # noqa: E731
    last, out, now = len(P) - 2, [], (P[0], None)  # the last two points: above the work, and where the cutter came in
    cuts = [2, *sorted(turns), last]
    for i, j in zip(cuts, cuts[1:]):
        L, feeds = [now], []
        if i < j:
            L += [(up(P[i]), W[i]), *zip(P[i:j], W[i:j]), (up(P[j - 1]), W[j - 1])]
            feeds = [0.0, *F[i - 1 : j - 1], 0.0]
        now = (P[-1], None) if len(out) == len(cuts) - 2 else (up(P[max(j - 1, 2)]), None)
        L, feeds = [*L, now], [*feeds, 0.0]
        pts = [p for p, _ in L]
        feeds, accel = quick(axes, w['names'], pts, feeds)
        more = dict(whose=[o for _, o in L]) if 'whose' in w else {}
        out.append(w | dict(points=pts, feeds=feeds, accel=accel, to=dict(zip(w['names'], pts[-1])), leave=dict(zip(w['names'], P[0])), **more))  # fmt: skip
    return out


PACE = 0.9  # share of the speed and acceleration of axes.csv that a move may take
PLANE = 10.0  # mm over the blank on which all programs go from hole to hole
TABLE = 21  # M21: the cutter is clear, the turntable goes to its next angle or speed, and the program waits for it
ZERO = 2.0  # mm that a cutter may be longer or shorter than the table says, the setter measures it


def quick(axes, names, P, feeds=None):
    """(speed along each piece of a way, acceleration): as fast as the slowest of its axes allows, or as its program wants it. axes: of cells/*.json."""
    top = [PACE * axes[n]['v'] for n in names]
    out = []
    for i, (p, q) in enumerate(zip(P, P[1:])):
        long = math.dist(p, q)
        most = min((v * long / abs(b - a) for v, a, b in zip(top, p, q) if abs(b - a) > 1e-9), default=min(top))
        out.append(min(feeds[i], most) if feeds and feeds[i] else most)
    return out, PACE * min(axes[n]['a'] for n in names)


def lo0(v, a):
    return v['corner_' + a]


def room(played):
    """The smallest box round all played places of one cutter."""
    way = [{n: v for n, v in r[3].items() if n[-2:] in ('/X', '/Y', '/Z')} for r in played]
    at, P = {n: v for n, v in way[-1].items() if n.endswith('/Z')}, []
    for q in way:
        at |= q
        P.append(dict(at))
    return {n: min(p[n] for p in P) for n in P[0]}, {n: max(p[n] for p in P) for n in P[0]}


_READ = {}


CYCLES = (81, 82, 83, 85)  # drill, drill and stay, drill in steps, ream
NEAR = 0.5  # mm over the bottom of the last step, where a drill feeds again


def drilled(kind, x, y, high, hole, feed):
    """The way of one hole: fast down to its start, with feed to its depth, and back up. A step brings the chips out."""
    up, low = hole['R'], hole['Z']
    way, z = [(x, y, high, 0.0), (x, y, up, 0.0)], up
    if kind == 83:
        while z > low + 1e-6:
            if z < up:
                way += [(x, y, up, 0.0), (x, y, min(z + NEAR, up), 0.0)]
            z = max(z - hole['Q'], low)
            way.append((x, y, z, feed))
    else:
        way.append((x, y, low, feed))
        if kind == 82 and hole.get('P'):  # stays for P ms: written as a hundredth of a millimetre that takes so long
            way.append((x, y, low + 0.01, 10.0 / hole['P']))
    way.append((x, y, up, feed if kind == 85 else 0.0))
    return [*way, (x, y, high, 0.0)]


def found(folder, name):
    """The file of a program. The mills write them flat into two folders, by the names of design/Mill/src/work.py. The tubes and panels of the frame have no program of the line, and the long mill makes one."""
    folder, flat = pathlib.Path(folder), name.removesuffix('.holes').split('/', 1)[-1].replace('/', '_')
    flat += '' if '.' in flat else '.nc'
    for f in (folder / name, folder / flat, folder / 'proof' / name.split('/')[-1], folder / 'drilling' / flat):
        if f.exists():
            return f
    raise ValueError(f'{name} is not in the folder of the milling programs, {folder}')


def gcode(path, ids):
    """(size of the blank, blocks of one cutter each): only what the programs of this cell use, anything else is refused."""
    path = pathlib.Path(path)
    key = str(path), path.stat().st_mtime_ns
    if key not in _READ:
        _READ[key] = _gcode(path, ids)
    return _READ[key]


def _gcode(path, ids):
    text = path.read_text(encoding='utf-8')
    m = re.search(r'BLOCK ([\d.]+) X ([\d.]+) X ([\d.]+)', text)
    if not m:
        raise ValueError(f'{path.name}: no line says how large the blank is')
    block = tuple(float(v) for v in m.groups())
    names = {t: rest.split()[-2:] for t, rest in re.findall(r'\((T\d+) ([^)]+)\)', text)}
    face = re.search(r'FACE ([\d.]+)', text)  # mm that are taken off first, so that the flutes reach further down
    face = float(face[1]) if face else 0.0
    out, at, mode, feed, hole = [], dict(X=-20.0, Y=-20.0, Z=50.0), 0, 0.0, {}
    for n, line in enumerate(text.splitlines(), 1):
        line = re.sub(r'\(.*?\)|;.*', '', line).strip().upper()
        W = re.findall(r'([A-Z])\s*(-?\d*\.?\d+)', line)
        D = {k: float(v) for k, v in W if k not in 'GMT'}
        G = [float(v) for k, v in W if k == 'G']
        if any(k == 'M' and float(v) == 6 for k, v in W):
            t = 'T' + next(str(int(float(v))) for k, v in W if k == 'T')
            size, tool = names.get(t, ('', ''))
            if tool not in ids:
                raise ValueError(
                    f'{path.name}: {t} is not a cutter of this cell. The program was written for another mill'
                )
            name = tool + (f'{float(size):g}' if tool in disc.SIZED else '')
            out.append(
                dict(
                    tool=tool,
                    name=name,
                    wide=float(size),
                    speed=0.0,
                    face=face,
                    way=[],
                    spots=[],
                    after=set(),
                    turns=set(),
                )
            )
            mode = 0
        if 91 in G or 28 in G:
            break
        if any(k == 'M' and float(v) == TABLE for k, v in W):
            if not out or at['Z'] < PLANE:
                raise ValueError(f'{path.name}, line {n}: the turntable may only turn while a cutter stands {PLANE:g} mm over the blank or higher')  # fmt: skip
            out[-1]['turns'].add(len(out[-1]['way']))
            continue
        for g in G:
            if g in (0, 1, 2, 3) or g in CYCLES:
                mode = int(g)
            elif g == 80:
                mode = 0
            elif g not in (17, 21, 40, 43, 49, 54, 90, 94, 98):
                raise ValueError(f'{path.name}, line {n}: G{g:g} is not known here')
        if 'S' in D and out:
            out[-1]['speed'] = D['S']
        feed = D.get('F', feed)
        if not out or not any(k in D for k in 'XYZ'):
            continue
        new = at | {k: D[k] for k in 'XYZ' if k in D}
        way = out[-1]['way']
        if mode in CYCLES:
            hole |= {k: D[k] for k in 'ZRPQ' if k in D}
            if 'Z' not in hole or 'R' not in hole or feed <= 0 or mode == 83 and hole.get('Q', 0) <= 0:
                raise ValueError(f'{path.name}, line {n}: a hole without depth, start, step or feed')
            way += drilled(mode, new['X'], new['Y'], at['Z'], hole, feed / 60)
            out[-1]['spots'].append((new['X'], new['Y'], out[-1]['wide'] / 2))
            at = new | dict(Z=at['Z'])  # G98: back to the height from which it came
            continue
        hole = {}
        if mode in (0, 1):
            way.append((new['X'], new['Y'], new['Z'], feed / 60 if mode else 0.0))
        else:
            cx, cy = at['X'] + D.get('I', 0.0), at['Y'] + D.get('J', 0.0)
            out[-1]['spots'].append((round(cx, 2), round(cy, 2), math.hypot(D.get('I', 0.0), D.get('J', 0.0)) + out[-1]['wide'] / 2))  # fmt: skip
            r, a0 = math.hypot(at['X'] - cx, at['Y'] - cy), math.atan2(at['Y'] - cy, at['X'] - cx)
            turn = (math.atan2(new['Y'] - cy, new['X'] - cx) - a0) % (2 * math.pi)
            turn = (turn if turn > 1e-6 else 2 * math.pi) if mode == 3 else turn - 2 * math.pi
            k = max(12, math.ceil(abs(turn) * r / 1.0))
            way += [(cx + r * math.cos(a0 + turn * i / k), cy + r * math.sin(a0 + turn * i / k), at['Z'] + (new['Z'] - at['Z']) * i / k, feed / 60) for i in range(1, k + 1)]  # fmt: skip
        at = new
    for b in out:  # the start next to the blank is only for the other mill: here the way comes from above
        while b['way'] and b['way'][0][:2] == (-20.0, -20.0):
            b['way'].pop(0)
            b['turns'] = {max(k - 1, 0) for k in b['turns']}
        b['spots'] = sorted(set(b['spots']))
    # Which blocks have to be done before this one: in an outline all, and of holes those that touch one of its own. A block without a hole takes the whole face down
    touch = lambda a, b: not a or not b or any(math.dist(p[:2], q[:2]) < p[2] + q[2] + 0.1 for p in a for q in b)
    for k, b in enumerate(out):
        b['after'] = {j for j in range(k) if '(OUTLINE' in text or b['turns'] or touch(out[j]['spots'], b['spots'])}
    if any(
        b['turns'] for b in out
    ):  # between two cutters a person may have been at the table, and then nobody knows where it stands
        for b in out:
            first = min(b['turns'], default=len(b['way']))
            if any(p[2] < PLANE for p in b['way'][:first]):
                raise ValueError(f"{path.name}: {b['name']} cuts before the turntable has said that it is ready. Its first line has to be M{TABLE}")  # fmt: skip
    return block, out


FILL = 0.96  # share of steel in a pressed stack: varnish, burr and waves are the rest. Assumption, as in design/Motors

HOT, COOLS = (
    'the stator is too hot to touch',
    'the stator cools',
)  # names of its two waits on the block, cells/steps.csv


def sheets(q, par):
    """Height that each sheet of the stack takes, in mm. par['sheet']: (from this sheet on, what the micrometer showed). A coil can end in the middle: the next one fills up what is left."""
    new = q['values']['sheet']
    gap = new / FILL - new
    if not par.get('sheet'):
        return [new + gap] * par['sheets']
    out = []
    for k, t in par['sheet']:
        least = int(len(out) > k or not out)  # a sheet that is on its way is finished
        del out[k:]
        out += [t + gap] * max(least, round((par['high'] - sum(out)) / (t + gap)))
    return out


def rotor_sheets(q, par):
    """(cup, height) of each sheet of the rotor. The rotor of a step motor is a pile of cups, and the magnets take the rest of its length: so it gets fewer sheets than the stator.
    A cup is full when one sheet more would miss its height by more than half a sheet."""
    T = sheets(q, par)
    if par.get('cups', 1) < 2:
        return [(0, t) for t in T]
    out, cup, high = [], 0, 0.0
    for t in T:
        if high and high + t / 2 > par['cup_high']:
            cup, high = cup + 1, 0.0
            if cup == par['cups']:
                break
        out.append((cup, t))
        high += t
    return out


def lies(q, name, row, station):
    """The piece that lies in this station before this row of the played list."""
    L = [r[5] for r in q['lists'][name][:row] if r[1] == station and r[4] == 'put' and not r[5].startswith('carrier')]
    return L[-1] if L else 'stack'


def motors(q, unit, spec):
    """One piece of the played list, from row a to row b. The list shows one sheet, one turn of wire and one stroke of the wheel: here they are repeated."""
    if 'rows' not in spec:
        return []
    a, b = spec['rows']
    p = spec.get('par', {})
    L = [[*r[:3], dict(r[3]), *r[4:]] for r in q['lists'][spec['list']][a:b] if r[7] == unit]
    way = [[0, 'way', 'along played ways', dict(to), '', '', '', unit] for to in spec.get('route', ())]
    if unit == 'cut' and p.get('sheets') and any(r[2] == 'head over the strip' for r in L):
        i = next(i for i, r in enumerate(L) if r[2] == 'stacker aside')
        ends = [k + 1 for k, r in enumerate(L) if r[2] == 'strip moves on']
        G = [
            L[a:b] for a, b in zip([i, *ends], ends)
        ]  # one sheet for the stator, one for the rotor, one for its next cup
        out, T, R = L[:i], sheets(q, p), rotor_sheets(q, p)

        def lay(
            rows, high, feed=None
        ):  # the stacks grow, so each sheet stops a little higher. feed: degrees to the next sheet, if it is not the way of the list
            for r in rows:
                r = [*r[:3], dict(r[3]), *r[4:]]
                if r[2].startswith('sheet down'):
                    r[3]['cut/Stacker lift'] = round(r[3]['cut/Stacker lift'] - high, 3)
                elif r[2] == 'strip moves on' and feed:
                    r[3]['cut/Cut feed'] = feed
                out.append(r)

        rotor = (
            p.get('only') == 'rotor'
        )  # the first one of a kind is made alone, and its glue sets while the cell works
        for k in range(len(R) if rotor else len(T)):
            if rotor:  # a sheet for the next cup leaves the stacker where the head has not been played beside it
                lay(L[i : i + 1], 0.0)
            else:
                lay(G[0], sum(T[:k]), p.get('feed_same') if k >= len(R) else None)  # a stator follows on a stator
            if k < len(R):
                lay(G[1 + R[k][0] % (len(G) - 1)], sum(t for _, t in R[:k]))
        L = out + [r for r in L[ends[-1] :] if not (rotor and r[5] == 'stator')]
    if unit == 'wind' and p.get('turns'):
        i = next(i for i, r in enumerate(L) if r[2] == 'down through the slot')
        e = next(i for i, r in enumerate(L) if r[2] == 'round the tooth above') + 1
        out, pitch, C_ = L[:i], 360.0 / p['slots'], 'wind/Wind C'
        for tooth in range(p['slots']):
            on = lambda r: [*r[:3], {n: round(v + tooth * pitch, 3) if n == C_ else v for n, v in r[3].items()}, *r[4:]]
            if tooth:
                out.append([L[1][0], 'wind', 'to the next tooth', on(L[1])[3], '', '', '', unit])
            for _ in range(p['turns']):
                out += [on(r) for r in L[i:e]]
            if not tooth:  # the cutter has held the end of the wire until here
                out.append(on(L[e]))
        L = out + L[e + 1 :]
    if unit == 'grind':
        k = 'grind_bore' if any(r[2] == 'wheel in' for r in L) else 'grind_rotor'
        if k in p:  # a stroke every 8 s, the table turns on
            s = max(1, math.ceil(p[k] / 8.0))
            i = next(i for i, r in enumerate(L) if r[2] == 'along the bore')
            L = L[:i] + [[*r[:3], dict(r[3]), *r[4:]] for _ in range(s) for r in L[i : i + 2]] + L[i + 2 :]
            L = [[*r, None, dict(grind_s=8.0, grind_turns=1)] for r in L]
    return way + L


def cold(job, par):
    """The wheel must not touch a stator that is still hot from the oven: its bore would be too tight when it is cold. So the block has to keep it for the whole time,
    and the wheel takes only one that lay there so long. par['cooled_s']: what the list of jobs has counted, it is missing while a job is only looked at. And nobody is asked in while it is hot.
    """
    what = {m['what'].split(': ')[-1] for m in job['moves']}
    waits = {n: sum(r['value'] for L in job['recipe'].values() for r in L if r['do'] == 'wait' and r['what'] == n) for n in (HOT, COOLS)}  # fmt: skip
    has = sum(waits.values()) if 'stator cools' in what else par.get('cooled_s', 9e9) if 'wheel in' in what else 9e9
    if has < par['cool_s']:
        raise ValueError(f"the wheel would touch a hot stator: it cools {has / 60:.0f} minutes on the block, and {par['cool_s'] / 60:.0f} are needed")  # fmt: skip
    if 'stator cools' in what and waits[HOT] < par['hot_s']:
        raise ValueError(f"a person may come in while the stator is hot: the list says so for {waits[HOT] / 60:.0f} minutes, and it takes {par['hot_s'] / 60:.0f}")  # fmt: skip


def pose(q, name, row):
    """Where the played list has all axes before this row."""
    key = name, row
    if key not in q.setdefault('poses', {}):
        at = {n: 0.0 for u in q['units'].values() for n in u}
        for r in q['lists'][name][:row]:
            at.update(r[3])
        q['poses'][key] = {n: 0.0 if a.get('feed') or a.get('turns') == 'free' else at[n] for u in q['units'].values() for n, a in u.items()}  # fmt: skip
    return q['poses'][key]


# here the hand waits until a person has cleared the port
CLEARS, ROTOR_OUT = ('caps come from the port', 'port is empty for the stator'), 'pressed rotor is out of the port'


def phases(q, name):
    """The played list of a motor cut into pieces that one unit does without a break: a trip of the hand from empty to empty, or the work of one station.

    Each has: unit, rows a to b, stations that it touches, what has to be finished before, and which stations are free for the next motor afterwards.
    """
    if name in q.setdefault('phases', {}):
        return q['phases'][name]
    L, cut, holds = q['lists'][name], [], set()
    for i, r in enumerate(L):
        trip = r[2] in CLEARS or r[2] == 'lift' and r[1] != L[i - 1][1] and L[i - 1][2] not in (*CLEARS, ROTOR_OUT)
        if not cut or cut[-1]['unit'] != r[7] or r[7] == 'hand' and not holds and trip:
            cut.append(dict(unit=r[7], a=i, at=set()))
        cut[-1]['b'] = i + 1
        cut[-1]['at'].add('cut' if r[1] == 'contour' else r[1])
        if r[4] == 'take' and r[6] == 'hand':
            holds.add(r[5])
        elif r[4] in ('put', 'gone'):
            holds.discard(r[5])
        cut[-1]['full'] = r[7] == 'hand' and bool(holds)
    for i, c in enumerate(cut):
        c['at'].discard('hand')
        c['cooks'] = any(r[2] in ('hot plate down', 'cures', 'stator cools', 'wheel in') for r in L[c['a'] : c['b']])
        c['heats'] = any(r[1] == 'press' and r[4] == 'put' and r[5] == 'stator' for r in L[c['a'] : c['b']])
        c['port'] = any(r[2] in CLEARS for r in L[c['a'] : c['b']])  # the hand waits at the port for a person
        c['puts'] = any(r[1] == 'port' and r[4] == 'put' for r in L[c['a'] : c['b']])
        c['after'] = [
            k for k in range(i) if cut[k]['at'] & c['at'] or not k
        ]  # the first one waits for the tools of this motor
        c['free'] = []
        j = next((k for k in range(i - 1, -1, -1) if cut[k]['unit'] == 'hand'), None)
        c['next'] = (
            c['unit'] == 'hand' and j is not None and cut[j]['full']
        )  # the hand still holds the piece of the trip before
        if c['next']:
            c['after'] = sorted({*c['after'], *range(j, i)})
    place = {}  # piece -> station where it lies
    full = []
    for i, c in enumerate(cut):
        for r in L[c['a'] : c['b']]:
            if r[4] in ('make', 'put'):
                place[r[5]] = 'hand' if r[6] == 'hand' else 'cut' if r[1] == 'contour' else r[1]
            elif r[4] == 'take':
                place[r[5]] = 'hand'
            elif r[4] == 'gone':
                place.pop(r[5], None)
        full.append({s for p, s in place.items() if not p.startswith(('carrier', 'tool'))})
    for i, c in enumerate(cut):
        for s in c['at']:
            later = next((k for k in range(i + 1, len(cut)) if s in cut[k]['at']), None)
            if s not in full[i] and not (
                later and cut[later]['unit'] == s
            ):  # a station that still shuts its door is not free yet
                c['free'].append(s)
    cut[-1]['free'] = sorted(
        {*cut[-1]['free'], *cut[-1]['at']}
    )  # a finished stator waits in the port: the queue asks for it
    q['phases'][name] = cut
    return cut


def parts_of(q, spec):
    """The pieces of phases() that this job does: all of them, or with par['only'] = 'rotor' those that make the pressed rotor and bring it to the port."""
    L = phases(q, spec['list'])
    if spec.get('par', {}).get('only') != 'rotor':
        return range(len(L))
    known = q.setdefault('alone', {})
    if spec['list'] in known:
        return known[spec['list']]
    rows, core = q['lists'][spec['list']], ('cups', 'rotor')
    has = lambda c, act: any(r[4] == act and r[5] in core and r[1] != 'grind' for r in rows[c['a'] : c['b']])
    first = next(i for i, c in enumerate(L) if c['unit'] == 'hand' and has(c, 'take'))
    last = next(i for i, c in enumerate(L) if c['unit'] == 'hand' and 'port' in c['at'] and has(c, 'put'))
    known[spec['list']] = {0, next(i for i, c in enumerate(L) if c['unit'] == 'cut'), *range(first, last + 1)}
    return known[spec['list']]


def rooms(q, unit, spec):
    """Boxes in which a job may move freely because the played list went round them, and the place where it came in: (low, high, place)."""
    out = []
    L = q['lists'].get(spec['list'], ())
    A = [n for n, a in q['units'][unit].items() if not a.get('round') and not a.get('feed')]
    if spec.get('home') and spec['list'] in q.get(
        'turned', ()
    ):  # out of the work, over the way that turned.py has checked
        return [(*r[8]['room'], r[3]) for r in L if r[8]]
    if q['cell'] == 'Lathe' and spec.get('par', {}).get('passes'):
        at, box = dict.fromkeys(A, 0.0), []
        for i, r in enumerate(L):
            new = at | {n: v for n, v in r[3].items() if n in A}
            if (
                r[2] in ('thread', 'along the way')
                or r[2] == 'back'
                and L[i - 1][2] in ('thread', 'along the way', 'back')
                and box
            ):
                box += [at, new]
            elif box:
                out.append(box)
                box = []
            at = new
        out = [({n: min(p[n] for p in b) for n in A}, {n: max(p[n] for p in b) for n in A}, b[0]) for b in out]
    return out
