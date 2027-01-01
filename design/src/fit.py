"""Does every chosen bought part really fit? Reads choice.txt (which part, how it is mounted) and Parts/*.csv (size, source, price).
A part that is larger than the space the study drew is given a clear place beside it, tested in every recorded pose against the machine,
its motors, its neighbours and their motors. Writes Parts/choice.csv (one row per item) and Parts/order.csv (one row per part number).
"""

import csv, itertools, json, pathlib, re, sys, collections as C, concurrent.futures as cf

sys.dont_write_bytecode = True
import aim, bodies, numpy as np, parts, rails, room, sight

H = pathlib.Path(__file__).resolve().parents[1]
P_ = H / 'Parts'
N2 = 32
nm = lambda s: re.sub(r' wall ?\d', '', s)
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
BOOK = {}
for f in sorted(P_.glob('*.csv'), key=lambda f: (f.name != 'found.csv', f.name)):
    if f.name in ('choice.csv', 'order.csv', 'drive_facts.csv', 'facts2.csv', 'mechanics.csv'):
        continue
    if not {'part_number', 'L_mm', 'read'} <= set(open(f, encoding='utf-8-sig').readline().strip().split(',')):
        continue  # tables of dimensions, not of parts
    for x in rd(f):
        k = x['part_number'].strip()
        if k and (k not in BOOK or not BOOK[k]['L_mm'] and x['L_mm']):
            BOOK[k] = dict(x, file=f.name)


def num(s):
    v = re.findall(r'\d+(?:\.\d+)?', s or '')
    return float(v[-1]) if v else None


def size(k):
    v = [num(BOOK[k][c]) for c in ('L_mm', 'W_mm', 'H_mm')]
    return tuple(v) if all(v) else None


def table():
    """Lines: 'TYPE | parts | how | made pieces | note' or 'machine:item,item | ...'. parts: 'PN x2 @LxWxH + PN'. The first is the body that must fit."""
    T = {}
    R = []
    X = []
    for l in open(H / 'inputs/choice.txt', encoding='utf-8'):
        if not l.strip() or l[0] == '#':
            continue
        k, ps, how, made, note = ([x.strip() for x in l.split('|')] + [''] * 4)[:5]
        L = []
        for s in ps.split(' + ') if ps else []:
            g = re.fullmatch(r'(.*?)(?: x(\d*\.?\d+))?(?: @([\dx.]+))?', s.strip())
            pn = g[1]
            assert pn in BOOK, ('no such part in Parts/', pn, l[:60])
            L.append((pn, float(g[2] or 1), tuple(float(v) for v in g[3].split('x')) if g[3] else size(pn), bool(g[3])))
        assert how in (
            'added',
            'in',
            'direct',
            'beside',
            'cup',
            'remote',
            'none',
            'make',
            'custom',
            'board',
            'test',
            'same',
            'open',
        ), l
        e = dict(parts=L, how=how, made=int(made or 0), note=note, line=k)
        if k[0] == '+':
            X.append((*k[1:].split(':', 1), e))
        elif ':' in k:
            m, n = k.split(':', 1)
            R += [
                (
                    m,
                    re.compile(re.sub(r'\\\#', r'-?[\\d.]+(_-?[\\d.]+)?', re.escape(x.strip()).replace(r'\*', '.*'))),
                    e,
                )
                for x in n.split(',')
            ]
        else:
            T[k] = e
    return T, R, X


T, R, X = table()
USED = C.Counter()


def pick(m, name):
    h = [e for mm, r, e in R if mm == m and r.fullmatch(name)]
    e = h[0] if h else T.get(parts.route(m, name)['type'])
    if e is None and parts.route(m, name)['route'][:5] == 'make:':
        e = dict(parts=[], how='make', made=0, note='', line='')  # already a made part in amend.py
    if e is None:
        raise KeyError((m, name, parts.route(m, name)['type']))
    USED[e['line']] += 1
    return e


def items(m, q):
    """Bought things of this machine that no axis motor already covers."""
    ax = {}
    for x in rd(H / 'data/axes.csv'):
        if x['machine'] == m and x['motor'].startswith(('A6-', 'CS-', 'Actuonix')):
            for i in re.split(r', | \+ ', x['items']):
                ax[i] = x['motor']
    out = C.OrderedDict()
    for p in q['parts']:
        n = nm(p['name'])
        if n in ax:
            continue
        try:
            k = parts.route(m, n)['route']
        except KeyError:
            k = ''
        if p['material'] in ('bought', 'pcb') or k in ('buy', 'custom'):
            out.setdefault(n, []).append(p)  # finalise.py turns some steel rails into bought ones
    return out


def inside(d, s):
    """Smallest free wall when a body goes into the space, best way round. None when it does not fit."""
    w = [min(b - a for a, b in zip(o, s)) for o in itertools.permutations(d)]
    return max(w) if max(w) >= -0.05 else None


def packed(d, n, s):
    """n equal bodies in one space, laid out as a block."""
    b = None
    for o in itertools.permutations(d):
        c = [int((v + 0.05) // a) for a, v in zip(o, s)]
        if c[0] * c[1] * c[2] >= n:
            b = max(b if b is not None else -9, min(v - a for a, v in zip(o, s)))
    return b


def cups(g, L):
    """Cups that are taller or wider than drawn reach lower. Run the full recorded motion again with their real size."""
    import copy, sweep

    src = {}
    own = C.defaultdict(set)
    for m, n, d in L:
        q = src.setdefault(m, copy.deepcopy(g[m]))
        for p in q['parts']:
            if nm(p['name']) == n:
                top = p['centre'][2] + p['size'][2] / 2
                h = max(p['size'][2], d[2])
                p['size'] = [max(p['size'][0], d[0]), max(p['size'][1], d[1]), h]
                p['centre'] = [*p['centre'][:2], top - h / 2]
                own[m].add(p['id'])
                p['down'] = h
    out, _ = sweep.main({**g, **src}, names=list(src))
    hit = C.defaultdict(set)
    for m, v in out.items():
        for a, b, d, why in v:
            for x, y in ((a, b), (b, a)):
                if x['id'] in own[m] and not why and not y['payload']:
                    hit[m, nm(x['name'])].add(y['name'])
    return hit


CAMS = {
    'IMX708-M12': 430,
    'MU051MG-SY': 740,
    '82635DSD405': 740,
}  # how far away the computer may stand, mm: ribbon cable of 500 mm, or USB cable of 1 m


LENS = {}  # machine, camera: the lens sight.py chose


def main():
    g = json.loads((H / 'data/source.json').read_text())
    W = rails.world()
    fr = rails.frame()
    mb = rails.motor_boxes()
    BOD = bodies.load(motors=False)
    REP = bodies.replaced()
    ms = rd(H / 'data/motor_space.csv')
    rows = []
    todo = C.defaultdict(list)
    aims = C.defaultdict(list)
    cp = []
    for m, q in g.items():
        if m == 'FRAME':
            continue
        grp = {nm(p['name']): p['group'] for p in q['parts']}
        for n, ps in items(m, q).items():
            try:
                r = parts.route(m, n)
            except KeyError:
                continue  # not in the list of open items: part of another purchased unit, checked by release.py
            if {p['id'] for p in ps} <= REP.get(m, set()):
                rows.append(
                    dict(
                        machine=m,
                        item=n,
                        type=r['type'],
                        how='stage',
                        maker='',
                        part_number='',
                        quantity='',
                        body_mm='',
                        space_mm='',
                        result='its place is taken by the real stage',
                        moved_mm='',
                        made_pieces=0,
                        also='',
                        evidence='',
                        price='',
                        currency='',
                        stock_or_lead='',
                        source_url='',
                        note='Part of the bought unit or made stage listed in Parts/mechanics.csv',
                    )
                )
                continue
            e = pick(m, n)
            lo = np.min([room.box(p)[0] for p in ps], 0)
            hi = np.max([room.box(p)[1] for p in ps], 0)
            s = [float(v) for v in hi - lo]
            x = dict(
                machine=m,
                item=n,
                type=r['type'],
                how=e['how'],
                maker='',
                part_number='',
                quantity='',
                body_mm='',
                space_mm='x'.join(f'{v:.4g}' for v in s),
                result='',
                moved_mm='',
                made_pieces=e['made'],
                also='',
                evidence='',
                price='',
                currency='',
                stock_or_lead='',
                source_url='',
                note=e['note'],
            )
            if e['parts']:
                pn, k, d, own = e['parts'][0]
                b = BOOK[pn]
                x.update(
                    maker=b['maker'],
                    part_number=pn,
                    quantity=f'{k:g}',
                    body_mm='x'.join(f'{v:g}' for v in d) if d else '',
                    also=' + '.join(
                        f'{BOOK[p]["maker"]} {p}' + (f' x{q_:g}' if q_ != 1 else '') for p, q_, *_ in e['parts'][1:]
                    ),
                    evidence=b['read'],
                    price=b['price'],
                    currency=b['currency'],
                    stock_or_lead=b['stock_or_lead'],
                    source_url=b['source_url'],
                )
                if (m, n) in aim.AIM or sight.mine(m, n):
                    x['result'] = '?'
                    aims[m].append(x)
                elif e['how'] == 'remote':
                    x['result'] = 'in the cabinet or on the pipe'
                elif d is None:
                    x['result'] = 'size not published on the page read'
                elif e['how'] == 'cup':
                    cp.append((x, d, max(0.0, d[2] - s[2])))
                elif e['how'] in ('custom', 'board'):
                    x['result'] = {'custom': 'ordered to our drawing', 'board': 'ordered to our data'}[e['how']]
                else:
                    w = packed(d, max(1, int(np.ceil(k))), s) if e['how'] != 'beside' else None
                    if w is not None:
                        x['result'] = 'inside the space'
                    else:
                        x['result'] = '?'
                        todo[m].append((x, tuple(float(np.ceil(v * 10) / 10) for v in d)))
            else:
                x['result'] = {
                    'make': 'made here',
                    'custom': 'ordered to our drawing',
                    'board': 'ordered to our data',
                    'test': 'work piece',
                    'same': 'part of another item',
                    'none': 'not needed',
                    'open': 'OPEN',
                }[e['how']]
            rows.append(x)
    tries = {}
    for (
        m,
        q,
    ) in g.items():  # the camera cable is short, so a small computer for two cameras stands on the fixed frame close by
        cam = [x for x in rows if x['machine'] == m and x['part_number'] in CAMS]
        b = BOOK['SC1111']
        far_ = min([CAMS[x['part_number']] for x in cam] or [740])
        ch_ = {x['item']: x['part_number'] for x in cam}
        q_ = {nm(p['name']): p for p in q['parts']}
        at_ = lambda p, P: np.array(p['centre']) + np.array((P.get(p['group']) or [0, 0, 0])[:3], float)

        def runs(
            c,
        ):  # longest cable run over the whole travel, per part that could carry the computer; a fixed part is preferred
            run = {}
            for p in q['parts']:
                if (
                    p['payload']
                    or p['material'] not in ('aluminium', 'steel')
                    or max(p['size']) < 60
                    or inside((95, 70, 35), p['size']) is not None
                    or re.search(r', | \+ ', p['name'])
                    or p['group'] not in ('fixed', *(k['group'] for k in c))
                ):
                    continue
                v = max(
                    float(np.maximum(abs(at_(k, P) - at_(p, P)) - np.array(p['size']) / 2, 0).sum())
                    for k in c
                    for P in q['poses'] or [{}]
                )
                if v < min(CAMS[ch_[nm(k['name'])]] for k in c):
                    run[nm(p['name'])] = v + 740 * (p['group'] != 'fixed')
            return run

        sets = []
        for i in range(0, len(cam), 2):
            k = cam[i : i + 2]
            sets += (
                [k]
                if len(k) == 1 or sum(v < far_ for v in runs([q_[v['item']] for v in k]).values()) > 5
                else [[v] for v in k]
            )  # two cameras too far apart get a computer each
        for i, k in enumerate(sets):
            c = [q_[v['item']] for v in k]
            run = runs(c)
            n = 'Vision computer' + (f' {i + 1}' if len(sets) > 1 else '')
            assert run, (m, n)
            b = BOOK['SC1176' if len(k) == 1 else 'SC1111']
            bd = (80.0, 34.0, 22.0) if len(k) == 1 else (95.0, 70.0, 35.0)
            x = dict(
                machine=m,
                item=n,
                type='V1',
                how='beside',
                maker=b['maker'],
                part_number=b['part_number'],
                quantity='1',
                also='',
                body_mm='x'.join(f'{v:g}' for v in bd),
                space_mm='',
                result='?',
                made_pieces=1,
                evidence=b['read'],
                price=b['price'],
                currency=b['currency'],
                stock_or_lead=b['stock_or_lead'],
                source_url=b['source_url'],
                note='For ' + ', '.join(v['item'] for v in k),
            )
            rows.append(x)
            todo[m].append((x, bd))
            tries[m, n] = (sorted(run, key=run.get)[:30], c, min(CAMS[ch_[nm(k_['name'])]] for k_ in c) + 60)

    def cable(m, item, r):
        gr = next(p['group'] for p in g[m]['parts'] if nm(p['name']) == r['item'])
        return max(
            float(
                np.maximum(
                    abs(
                        np.array(k['centre'])
                        + np.array((P.get(k['group']) or [0, 0, 0])[:3])
                        - np.array([float(v) for v in r['centre'].split()])
                        - np.array((P.get(gr) or [0, 0, 0])[:3])
                    )
                    - 35,
                    0,
                ).sum()
            )
            for k in tries[m, item][1]
            for P in g[m]['poses'] or [{}]
        )

    hit = cups(g, [(x['machine'], x['item'], d) for x, d, _ in cp])
    for x, d, gr in cp:
        v = sorted(hit.get((x['machine'], x['item']), ()))
        x['result'] = (
            f'reaches {gr:.0f} mm lower, clear' if not v else f'reaches {gr:.0f} mm lower and meets ' + ', '.join(v[:3])
        )
    placed = C.defaultdict(list)
    M2 = {f'motor {n}': (np.array([v[3:]]), {}) for n, v in enumerate(mb)}
    jobs = []
    base = {}
    at = lambda m, x: tries[m, x['item']][0][0] if (m, x['item']) in tries else x['item']
    motor = lambda m: [
        dict(
            centre=[float(k) for k in v['centre'].split()],
            size=[float(k) for k in v['box'].split('x')],
            group=v.get('group')
            or next(p['group'] for p in g[m]['parts'] if nm(p['name']) == v['item'].split(' + ')[0]),
            id='',
        )
        for v in ms
        if v['machine'] == m and v['box']
    ] + BOD.get(m, [])
    for m, L in aims.items():  # cameras and lasers first: they only work at the right distance
        ext = rails.outside({**W, **{k: v for k, v in M2.items() if mb[int(k[6:])][0] != m}}, fr, m)
        L.sort(key=lambda x: x['item'] != 'depth gauge')  # it needs a mirror and has the least choice
        for go in range(4):  # the one that found no room gets the first choice in the next round
            placed[m] = []
            res = {}
            for x in L:
                a = (m, x['item'], g[m], ext, motor(m) + placed[m])
                r = res[x['item']] = (
                    sight.one(a, x['part_number'], 'LED-BAR' in x['also']) if sight.mine(m, x['item']) else aim.one(a)
                )
                gr = next(p['group'] for p in g[m]['parts'] if nm(p['name']) == x['item'])
                if 'centre' in r:
                    placed[m] += [
                        dict(centre=[float(v) for v in c_], size=[float(v) for v in s_], group=gr, id='')
                        for c_, s_ in [(r['centre'], r['size'])]
                        + ([(r['mirror'], (12, 12, 12))] if 'mirror' in r else [])
                    ]
            if all('centre' in r for r in res.values()):
                break
            L = sorted(L, key=lambda x: 'centre' in res[x['item']])
        for x in L:
            r = res[x['item']]
            x['made_pieces'] = max(1, int(x['made_pieces']))
            if 'centre' not in r:
                x['result'] = 'NO ROOM'
                continue
            p = next(p for p in g[m]['parts'] if nm(p['name']) == x['item'])
            x.update(
                result='beside the item, ' + r['result'],
                centre=' '.join(f'{v:.1f}' for v in r['centre']),
                box='x'.join(f'{v:g}' for v in r['size']),
                moved_mm=round(float(np.linalg.norm(r['centre'] - np.array(p['centre']))), 1),
                looks=(
                    f"{r['dir']}|{r['target']}|{r['far']:.1f}"
                    if 'lens' in r
                    else f"{aim.AIM[m, x['item']][1]}|{r['target']}|{re.search('from (.+?) mm', r['result'])[1]}"
                ),
            )
            if 'lens' in r:  # the lens that gives the field at this distance, in place of the one in the list
                old = [v for v in x['also'].split(' + ') if 'M12-LENS' not in v and 'Commonlands' not in v]
                new = [] if r['lens'] not in BOOK else [f"{BOOK[r['lens']]['maker']} {r['lens']}"]
                x['also'] = ' + '.join(new + [v for v in old if v])
                LENS[m, x['item']] = r['lens']
            x['note'] += (
                ('. ' if x['note'] else '')
                + f"Looks at {r['target']}; slotted holes give 8 mm of adjustment"
                + (f". Mirror at {' '.join(f'{v:.1f}' for v in r['mirror'])}" if 'mirror' in r else '')
            )
            if 'mirror' in r:
                x['also'] += (' + ' if x['also'] else '') + 'Edmund Optics 43-790'
    for m, L in todo.items():
        had = list(placed[m]) + BOD.get(m, [])  # sensors, then rails, screws and brackets of the stages
        for v in ms:
            if v['machine'] == m and v['box']:
                had.append(
                    dict(
                        centre=[float(k) for k in v['centre'].split()],
                        size=[float(k) for k in v['box'].split('x')],
                        group=v.get('group')
                        or next(p['group'] for p in g[m]['parts'] if nm(p['name']) == v['item'].split(' + ')[0]),
                    )
                )
        near = {k: v for k, v in M2.items() if mb[int(k[6:])][0] != m}
        jobs.append(
            (
                m,
                g[m],
                [
                    dict(
                        axis=x['item'],
                        items=at(m, x),
                        motor='',
                        type='body',
                        note='',
                        brake='',
                        gearing='',
                        dims=d,
                        solid=(m, x['item']) in tries,
                    )
                    for x, d in L
                ],
                rails.outside({**W, **near}, fr, m),
                had,
            )
        )
    jobs.sort(key=lambda j: -len(j[2]))
    with cf.ProcessPoolExecutor(12) as ex:
        res = {j[0]: r for j, r in zip(jobs, ex.map(room.one, jobs))}
        for _ in range(29):  # a computer without room there goes to the next frame part
            again = []
            for j in jobs:
                bad = [
                    v
                    for v in res[j[0]]
                    if (j[0], v['axis']) in tries
                    and (
                        v['result'] == 'NO ROOM'
                        or float(v['outside_mm'] or 0) > 0
                        or cable(j[0], v['axis'], v) > tries[j[0], v['axis']][2]
                    )
                    and len(tries[j[0], v['axis']][0]) > 1
                ]
                if not bad:
                    continue
                for v in bad:
                    tries[j[0], v['axis']][0].pop(0)
                keep = [
                    dict(
                        centre=[float(k) for k in v['centre'].split()],
                        size=[float(k) for k in v['box'].split('x')],
                        group=next(p['group'] for p in g[j[0]]['parts'] if nm(p['name']) == v['item']),
                    )
                    for v in res[j[0]]
                    if v not in bad and v['box']
                ]
                again.append(
                    (
                        j[0],
                        j[1],
                        [
                            dict(a, items=tries[j[0], a['axis']][0][0])
                            for a in j[2]
                            if a['axis'] in {v['axis'] for v in bad}
                        ],
                        j[3],
                        [*j[4], *keep],
                    )
                )
            for a, r in zip(again, ex.map(room.one, again)):
                n_ = {v['axis'] for v in r}
                res[a[0]] = [v for v in res[a[0]] if v['axis'] not in n_] + r
    for m, L in todo.items():
        for x, d in L:
            r = next(v for v in res[m] if v['axis'] == x['item'])
            lo = room.box(next(p for p in g[m]['parts'] if nm(p['name']) == r['item']))
            x['result'] = r['result']
            x['box'] = r['box']
            x['centre'] = r['centre']
            if r['centre']:
                x['moved_mm'] = round(
                    float(np.linalg.norm([float(a) - (b + c) / 2 for a, b, c in zip(r['centre'].split(), *lo)])), 1
                )
            x['made_pieces'] = max(1, int(x['made_pieces']))
            if (m, x['item']) in tries and r['centre']:  # cable run, longest over the whole travel
                x['moved_mm'] = round(cable(m, x['item'], r))
                x['note'] += f". Fixed to {r['item']}"
    for m, n, e in X:
        for i, (pn, k, d, _) in enumerate(e['parts'] or [('', 0, None, 0)]):
            b = BOOK.get(pn, {})
            rows.append(
                dict(
                    machine=m,
                    item=n,
                    type='added',
                    how='added',
                    maker=b.get('maker', ''),
                    part_number=pn,
                    quantity=f'{k:g}' if pn else '',
                    body_mm='x'.join(f'{v:g}' for v in d) if d else '',
                    result='built into this item',
                    made_pieces=0 if i else e['made'],
                    evidence=b.get('read', ''),
                    price=b.get('price', ''),
                    currency=b.get('currency', ''),
                    stock_or_lead=b.get('stock_or_lead', ''),
                    source_url=b.get('source_url', ''),
                    note='' if i else e['note'],
                )
            )
    F = [
        'machine',
        'item',
        'type',
        'how',
        'maker',
        'part_number',
        'quantity',
        'also',
        'body_mm',
        'space_mm',
        'result',
        'moved_mm',
        'centre',
        'box',
        'looks',
        'made_pieces',
        'evidence',
        'price',
        'currency',
        'stock_or_lead',
        'source_url',
        'note',
    ]
    with open(P_ / 'choice.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, F, lineterminator='\n', restval='')
        w.writeheader()
        w.writerows(rows)
    O = C.OrderedDict()
    for x in rows:
        if not x['part_number']:
            continue
        mul = N2 if x['machine'] == 'N02' else 1
        lens = LENS.get((x['machine'], x['item']))
        for pn, k in [(x['part_number'], float(x['quantity']))] + (
            [
                (lens if lens and re.match('M12-LENS|CIL', p) else p, q_)
                for p, q_, *_ in pick(x['machine'], x['item'])['parts'][1:]
                if not (lens and lens not in BOOK and re.match('M12-LENS|CIL', p))  # the camera comes with this lens
            ]
            + ([('43-790', 1)] if 'Mirror at' in x['note'] else [])
            if x['how'] != 'added' and not x['item'].startswith('Vision computer')
            else []
        ):
            o = O.setdefault(
                pn,
                dict(
                    maker=BOOK[pn]['maker'],
                    part_number=pn,
                    quantity=0.0,
                    what=BOOK[pn]['description'][:110],
                    used_in=set(),
                    evidence=BOOK[pn]['read'],
                    price=BOOK[pn]['price'],
                    currency=BOOK[pn]['currency'],
                    stock_or_lead=BOOK[pn]['stock_or_lead'],
                    source_url=BOOK[pn]['source_url'],
                    warning=BOOK[pn]['note'][:220],
                ),
            )
            o['quantity'] += k * mul
            o['used_in'].add(x['machine'])
    worm = set(O['RM-ASMO-05Y']['used_in']) if 'RM-ASMO-05Y' in O else set()  # counted from choice.csv above
    for x in rd(P_ / 'mechanics.csv'):  # screws, rails, gearboxes, belts and couplings of every driven axis
        pn, k = x['part_number'], float(x['quantity'] or 0) * (N2 if x['machine'] == 'N02' else 1)
        if (
            not pn
            or not k
            or pn.startswith('see ')
            or pn == 'inside the purchased unit'
            or (x['machine'] == 'N05' and x['role'] == 'rack')  # the feed rack of N05 is the KHK rack of its own line
        ):
            continue
        if (
            pn == '24 V worm gearmotor'
        ):  # one that stands in choice.csv too counts there. Those with a drawn unit of their own stand only here
            if x['machine'] in worm:
                continue
            pn = 'RM-ASMO-05Y'
        b = BOOK.get(pn, {})
        o = O.setdefault(
            pn,
            dict(
                maker=x['maker'] or b.get('maker', ''),
                part_number=pn,
                quantity=0.0,
                what=x['role'] + ': ' + (b.get('description') or x['detail'])[:100],
                used_in=set(),
                evidence=b.get('read', 'datasheet'),
                price=b.get('price', ''),
                currency=b.get('currency', ''),
                stock_or_lead=b.get('stock_or_lead', ''),
                source_url=x['source_url'] or b.get('source_url', ''),
                warning=(b.get('note') or x['note'])[:220],
            ),
        )
        o['quantity'] += k
        o['used_in'].add(x['machine'])
    for pn, k in (
        ('PLY17', 5),
    ):  # floor of the aisle: twelve panels of film-faced plywood on 13 mm packers, screwed down, with anti-slip strips. Galvanised grating cost 1,590 USD
        b = BOOK[pn]
        O[pn] = dict(
            maker=b['maker'],
            part_number=pn,
            quantity=k,
            what=b['description'][:110],
            used_in={'FRAME'},
            evidence=b['read'],
            price=b['price'],
            currency=b['currency'],
            stock_or_lead=b['stock_or_lead'],
            source_url=b['source_url'],
            warning=b['note'][:220],
        )
    for o in O.values():
        o['quantity'] = int(np.ceil(o['quantity'] - 1e-6))
        o['used_in'] = ' '.join(sorted(o['used_in']))
    with open(P_ / 'order.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, next(iter(O.values())), lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(O.values(), key=lambda o: (o['maker'], o['part_number'])))
    return rows, O


if __name__ == '__main__':
    import time

    t = time.time()
    rows, O = main()
    c = C.Counter(x['result'].split(',')[0].split(' and meets')[0] for x in rows)
    print(dict(c), 'parts to order', len(O), round(time.time() - t, 1), 's')
    bad = [
        x
        for x in rows
        if x['result'] in ('NO ROOM', 'OPEN') or 'meets' in x['result'] or 'not published' in x['result']
    ]
    for x in bad:
        print('  ', x['machine'], '|', x['item'], x['space_mm'], '|', x['part_number'], x['body_mm'], '|', x['result'])
    print('lines never used', [k for k in list(T) + [e['line'] for *_, e in R] if not USED[k]])
    print('made pieces', sum(int(x['made_pieces']) * (N2 if x['machine'] == 'N02' else 1) for x in rows))
    sys.exit(1 if any(x['result'] == 'NO ROOM' or 'meets' in x['result'] for x in rows) else 0)
