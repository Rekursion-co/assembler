"""Reads the papers of our own motors back as a workshop would: sheets, parts lists, steps, outlines and the order of the first line.

python src/ownmotorcheck.py                    looks at Motors/made and FirstLine/order.csv
python src/ownmotorcheck.py --order <folder>   takes order.csv and own_motors.csv from a trial run of firstline.py --out <folder>
python src/ownmotorcheck.py --test             plants faults, each has to be noticed

headfit.py asks the same of pump head, worm gear, fans, gripper and feed roller, stripfit.py of the drive boards and of the plugs.
It takes sizes from the text of the PDF and from the DXF, not from ownparts.py that drew them. The cell, the magnets and the bought motors come from their own tables.
motorfit.py asks whether the cell has the loose parts, the moves and the stops that these motors need.
"""

import ast, collections as C, copy, csv, math, pathlib, re, sys

sys.dont_write_bytecode = True
import fits, headfit, motorfit, stripfit

H = pathlib.Path(__file__).resolve().parents[1]
MADE = H / 'Motors/made'
f = lambda v: float(v or 0)
LINE = re.compile(r'^ *(\d+) ([xyz-]) +((?:[xyz] -?[\d.]+ +)*)(-?[\d.]+) +(-?[\d.]+)  (.*)$')
WASTE = 0.08
CORE = lambda k: {'A15': 'M15', 'A15L': 'M15L', **headfit.SAME}.get(
    k, k if k in ('M42P', 'M60F', 'M60S') else k.rstrip('B')
)


def rd(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def sheets_of(pdf):
    """{part: dict(size, rows, text)} from the pages of one PDF."""
    import fitz

    out, doc = {}, fitz.open(pdf)
    k = pathlib.Path(pdf).stem
    name = None
    for i, page in enumerate(doc, 1):
        t = page.get_text()
        L = t.split('\n')
        m = next((x for x in L if re.fullmatch(rf'{k} [a-z ]+(, continued)?', x)), None)
        if not m:
            name = None
            continue
        if not m.endswith('continued'):
            name = m[len(k) + 1 :].replace(' ', '_')
            s = next(re.match(r'Size ([\d.]+) x ([\d.]+) x ([\d.]+)', x) for x in L if x.startswith('Size '))
            out[name] = dict(page=i, size=[float(v) for v in s.groups()], rows=[], text=' '.join(L[L.index(m) :]))
        for x in L:
            r = LINE.match(x)
            if r and name:
                at = {a: float(v) for a, v in re.findall(r'([xyz]) (-?[\d.]+)', r[3])}
                out[name]['rows'].append(dict(axis=r[2], at=at, a=float(r[4]), b=float(r[5]), what=r[6]))
    return out, len(doc)


def outline(p):
    """Polylines and circles of a DXF."""
    T = p.read_text().split('\n')
    P, R, i = [], [], 0
    now = None
    while i + 1 < len(T):
        a, b = T[i], T[i + 1]
        i += 2
        if a == '0':
            now = b
            if b == 'POLYLINE':
                P.append([])
            if b == 'CIRCLE':
                R.append({})
        elif now == 'VERTEX' and a in ('10', '20'):
            P[-1].append(float(b)) if a == '10' else P[-1].append((P[-1].pop(), float(b)))
        elif now == 'CIRCLE' and a in ('10', '20', '40'):
            R[-1][a] = float(b)
    return P, [(c['10'], c['20'], 2 * c['40']) for c in R]


def read(order=None):
    X = {n: rd(MADE / f'{n}.csv') for n in ('parts', 'steps', 'open', 'front', 'work', 'brakes', 'cost', 'index')}
    I = H / 'Motors/inputs'
    X |= {n: rd(I / f'{n}.csv') for n in ('own_bought', 'own_glue', 'motor_parts', 'replaces')}
    X |= headfit.read() | stripfit.read()
    X |= motorfit.read() | dict(prices=rd(I / 'prices.csv'), core=CORE)
    X['magnetic'] = {r['motor']: r for n in ('step', 'magnet') for r in rd(I / f'{n}_motors.csv')}
    X['cell'] = {(r['motor'], r['piece']): r for r in rd(H / 'Motors/data/pieces.csv')}
    X['motors'] = {r['motor']: r for r in rd(H / 'Motors/data/motors.csv')}
    X['moves'] = [(r['motor'], r['station']) for r in rd(H / 'Motors/data/moves.csv')]
    X['pdf'], X['pages'] = {}, {}
    for k in sorted({r['motor'] for r in X['parts']}):
        X['pdf'][k], X['pages'][k] = sheets_of(MADE / f'{k}.pdf')
    X['dxf'] = {p.stem: outline(p) for p in MADE.glob('*.dxf')}
    t = (H / 'src/motorend.py').read_text(encoding='utf-8')
    X['bought'] = ast.literal_eval(re.search(r'^MOTOR = (\{.*\})$', t, re.M)[1])
    o = pathlib.Path(order) if order else H / 'FirstLine'
    X['order'] = rd(o / 'order.csv')
    X['count'] = {r['motor']: int(f(r['pieces'])) for r in rd(o / 'Making/own_motors.csv')}
    return X


def ring(spec):
    """Bore, outside and width of a bearing from the words of the shop list."""
    return [float(v) for v in re.search(r'bearing ([\d.]+) x ([\d.]+) x ([\d.]+)', spec).groups()]


def blank(stock, long, size, text=''):
    """True when the part comes out of its piece of bar, flat or sheet. A folded one is longer before it is bent."""
    v = [float(x) for x in re.findall(r'(?<=[ x])[\d.]+', stock)][-2:]
    if 'flat' in stock and re.search(r'\bBend \w+ times', text):
        return v[0] >= sorted(size)[1] and long >= size[0] + 2 * size[2]
    if 'flat' in stock:
        return all(a >= b for a, b in zip(sorted([*v, long]), sorted(size)))
    if 'round' in stock or 'square' in stock:
        return any(v[-1] >= max(size[:i] + size[i + 1 :]) and long >= size[i] + 0.4 for i in range(3))
    return long >= max(size)


def check(X):
    bad = []
    say = lambda k, t: bad.append(f'{k}: {t}')
    P = C.defaultdict(dict)
    for r in X['parts']:
        P[r['motor']][r['part']] = r
    shop = {r['key']: r for r in X['own_bought']}
    # 1 every part can be bought or made
    for k, L in P.items():
        for n, r in L.items():
            if r['comes'] == 'bought':
                b = shop.get(r['stock'])
                if not b or not r['maker'] or not (r['part_number'] or b['how'] in ('drawing', 'by need')):
                    say(k, f'{n} has no maker and number')
                if not f(r['usd_each']) or r['price_is'] not in ('exact', 'similar', 'guess'):
                    say(k, f'{n} has no price, or nobody says what kind of price')
                if r['price_is'] == 'exact' and not r['source'].startswith('http'):
                    say(k, f'{n} has an exact price without a page')
                if len(r['specification']) < 15:
                    say(k, f'{n}: nobody says what it is')
            elif r['comes'] == 'made' and r['price_is'] and n not in ('band', 'casting', 'coil') or n == 'coil':
                s = X['pdf'][k].get(n)
                if not s or str(s['page']) != r['page']:
                    say(k, f'{n} has no sheet, or not on page {r["page"] or "?"}')
                elif r['material'] not in s['text'] and r['material'].split(',')[0] not in s['text']:
                    say(k, f'{n}: the sheet has another material than the list')
                elif f"{r['pieces']} for each {'filter' if k in headfit.PLAIN else 'motor'}" not in s['text']:
                    say(k, f'{n}: the sheet has another number of pieces than the list')
                if not (r['stock'] and r['first'] and r['later'] and f(r['usd_each'])):
                    say(k, f'{n}: metal, machine or price is missing')
                if r['stock_mm'] and s and not blank(r['stock'], f(r['stock_mm']), s['size'], s['text']):
                    say(k, f'{n}: the blank is smaller than the part')
            elif r['comes'] == 'not drawn yet' and not any(o['motor'] == k and 'board' in o['what'] for o in X['open']):
                say(k, f'{n} is not drawn, and open.csv does not say so')
    for r in X['index']:
        if r['clash']:
            say(r['motor'], f"{r['part']} runs into {r['clash']}")
    # 2 sizes fit together
    for k in P:
        if k in headfit.BASE or k in headfit.PLAIN:  # a finished motor with something on it, or no motor at all
            continue
        c, m = CORE(k), {a: f(b) for a, b in X['magnetic'][CORE(k)].items() if re.fullmatch(r'[\d.]+', b or '')}
        cell = lambda n: X['cell'][c, n]
        fit(k, c, m, P[k], X, cell, say)
        lamination(k, c, m, P[k], X, say)
        work(k, c, P[k], X, say)
    motorfit.cells(X, say)
    headfit.heads(X, P, say)
    stripfit.look(X, P, say)
    order(P, X, say)
    return bad


def fit(k, c, m, L, X, cell, say):
    """Bearings, shaft, lengths, screws and the front of one motor, from its sheets."""
    S = X['pdf'][k]
    front = next((r for r in X['front'] if r['motor'] == k), None)
    if k == 'M60S':
        return
    a15 = k.startswith('A15')
    F, B, shaft = S.get('body' if a15 else 'front_cap'), S.get('rear_cap'), S.get('shaft')
    if not (F and B and shaft):
        return say(k, 'cap or shaft has no sheet')
    long = shaft['size'][2]
    dia = [(float(re.search(r'Ø([\d.]+)', r['what'])[1]), re.search(r'Ø[\d.]+ (\w\d)', r['what']), r['a'], r['b']) for r in shaft['rows'] if r['what'].startswith('outside')]  # fmt: skip
    seats = {}
    for part, s, up in (('front_bearing', F, 1), ('rear_bearing', B, -1)):
        d, D, w = ring(L[part]['specification'])
        q = [r for r in s['rows'] if re.match(rf'Ø{D:g} [HN]7', r['what'])]
        if a15 and up > 0:
            q = [r for r in q if r['a'] > 10]
        if not q:
            say(k, f'no seat Ø{D:g} with a fit for the {part.replace("_", " ")}')
            continue
        q = q[0]
        seats[part] = (d, D, w, q, re.search(r'([HN]7)', q['what'])[1])
        if not any(abs(x - d) < 0.005 and z and z[1] in ('h6', 'm6') for x, z, _, _ in dia):
            say(k, f'the shaft has no Ø{d:g} with a fit for the {part.replace("_", " ")}')
    if len(seats) < 2:
        return
    stack = f(cell('stator')['high'])
    head = f(cell('wound')['head'])
    # the front cap stands with its pilot down on the sheet, the rear cap with its open side down
    high_f, high_b = F['size'][2], B['size'][2]
    d, D, w, q, kind_f = seats['front_bearing']
    wave = (
        f(re.search(r'([\d.]+) (high )?in the motor', L['wave_washer']['specification'])[1])
        if 'wave_washer' in L
        else 0
    )
    washer = kind_f == 'H7' and not a15
    room = high_f - q['a'] - w - (wave if washer else 0)
    if not 0.25 <= room <= 1.6:
        say(k, f'the front bearing leaves {room:.2f} to the rotor')
    d2, D2, w2, q2, kind_b = seats['rear_bearing']
    rear = q2['b'] - w2 - (0 if washer or a15 else wave)
    if not 0.15 <= rear <= 1.6:
        say(k, f'the rear bearing leaves {rear:.2f} to the rotor')
    if not a15 and {kind_f, kind_b} != {'N7', 'H7'}:
        say(k, 'one ring has to be fixed and the other one has to slide')
    if not a15:
        free = re.search(r'([\d.]+) high without load', L['wave_washer']['specification'])
        if not free or float(free[1]) <= wave + 0.15:
            say(k, 'the wave washer is not pressed')
        D_ = seats['front_bearing' if washer else 'rear_bearing'][1]
        if not re.search(rf'wave washer {D_:g}$', L['wave_washer']['stock']):
            say(k, 'the wave washer belongs to another bearing')
    # room for the winding heads
    lip, deep = f(cell('stator')['lip']), f(cell('stator')['deep'])
    for n, s, h in (('front', F, high_f), ('rear', B, high_b)):
        big = [r for r in s['rows'] if r['what'].startswith('Ø') and abs(f(re.match(r'Ø([\d.]+)', r['what'])[1]) / 2 - deep) < 1.0 and f(re.match(r'Ø([\d.]+)', r['what'])[1]) / 2 > deep]  # fmt: skip
        inner = [r for r in s['rows'] if r['what'].startswith('outside') and lip - 2.5 < f(re.search(r'Ø([\d.]+)', r['what'])[1]) / 2 <= lip]  # fmt: skip
        if not big or not inner:
            say(k, f'the {n} cap has no pocket for the winding')
        elif max(r['b'] - r['a'] for r in big) < head + 0.35:
            say(k, f'the pocket of the {n} cap is {max(r["b"] - r["a"] for r in big):.2f} deep, the winding stands {head:g} out')  # fmt: skip
    # shaft
    out = f(front['shaft_out']) if front['shaft_out'] else None
    brake = f(front['long']) - high_f - high_b - stack
    if not a15:
        pilot = f(front['pilot_high'])
        cap = high_f - pilot
        body = cap + stack + high_b
        extra = {'M42B': 30, 'M57B': 36, 'M60B': 38}.get(k, 0)
        end = long - out - body - extra
        if k == 'M20A':  # its shaft goes on into the elbow of a hose behind the motor
            if not 3.2 <= long - out - f(front['long']) <= 3.6:
                say(k, f'the shaft stands {long - out - f(front["long"]):.1f} out behind, the elbow is 3.2 deep')
        elif k == 'M20':  # it goes on for the ring magnet of its drive board
            if not 3.9 <= end <= 4.5:
                say(k, f'the shaft stands {end:.1f} out behind, the ring magnet is 4 high')
        elif not -1.7 <= end <= 0.1:
            say(k, f'the shaft ends {-end:.2f} before the rear face')
        rear_room = f(front['long']) - body - extra
        if not 4.5 <= rear_room <= 12.5:
            say(k, f'{rear_room:.1f} mm are left for the encoder')
        table = f(X['motors'][c]['length_mm']) + extra
        if f(front['long']) > table + 0.05 and not any(o['motor'] == k and f"{f(front['long']):g} long" in o['what'] for o in X['open']):  # fmt: skip
            say(k, f"it is {front['long']} long, the machines count with {table:g}, and open.csv does not say so")
        # screws through the motor
        z = re.search(r'M([\d.]+)x(\d+)', L['body_screws']['part_number'])
        size, reach = float(z[1]), float(z[2])
        pocket = [r for r in B['rows'] if re.match(rf'Ø({ {3: 6.5, 4: 8, 2.5: 5, 2: 4.4}[size]:g})\b', r['what'])]
        hole = [r for r in B['rows'] if re.match(rf'Ø[\d.]+ for M{size:g}\b', r['what'])]
        thread = [r for r in F['rows'] if r['what'].startswith(f'M{size:g}-6H')]
        if len(pocket) < 4 or len(hole) < 4 or len(thread) < 4:
            say(k, 'the screws through the motor do not find four holes, four pockets and four threads')
        else:
            tip = pocket[0]['a'] + stack + cap - reach  # from the front face
            bite = high_f - max(thread[0]['a'], tip + pilot)
            if bite < 0.75 * size or tip < 1.0:
                say(
                    k, f'the screws through the motor hold in {bite:.1f} mm of thread and end {tip:.1f} behind the face'
                )
            if f(front['screw_in']) > tip and k[:3] == 'M42':
                say(k, f'screws of the machine may go {front["screw_in"]} in and meet those of the motor at {tip:.1f}')
            places = {(round(r['at']['x'] - B['size'][0] / 2, 1), round(r['at']['y'] - B['size'][1] / 2, 1)) for r in hole}  # fmt: skip
            back = {(round(r['at']['x'] - F['size'][0] / 2, 1), round(r['at']['y'] - F['size'][1] / 2, 1)) for r in thread}  # fmt: skip
            miss = [p for p in places if min(math.dist(p, b) for b in back) > 0.15]
            if miss:
                say(k, f'the screws through the motor miss their threads at {miss[0]}')
            r0, driver = math.hypot(*next(iter(places))), 35.0 if k[:3] == 'M60' else f(cell('stator')['half']) * 0.73 * math.sqrt(2)  # fmt: skip
            if k[:3] in ('M42', 'M57', 'M60') and abs(r0 - driver) > 0.3:
                say(k, f'the driver of the cell stands {driver:.1f} from the middle, the screws {r0:.1f}')
        # the front, as the bought motor has it
        if front['pilot'] and not any(re.match(rf"outside Ø{f(front['pilot']):g}\b", r['what']) and r['a'] < 0.01 and r['b'] > 0.9 * pilot for r in F['rows']):  # fmt: skip
            say(k, f"the front cap has no pilot Ø{front['pilot']}")
        t = X['bought'].get(int(c[1:3])) if c[:3] in ('M42', 'M57') else None
        if t:
            half = t[1] / 2
            want = 'M3' if c[:3] == 'M42' else 'M5'
            at = [r for r in F['rows'] if r['what'].startswith(want + '-6H') and all(abs(abs(r['at'][a] - F['size'][0] / 2) - half) < 0.06 for a in 'xy')]  # fmt: skip
            if len(at) != 4:
                say(k, f'the front has not four threads {want} on a square of {t[1]:g}')
            if abs(f(front['pilot']) - t[0]) > 0.001:
                say(k, f'the pilot is not Ø{t[0]:g} as at the bought motor')
            if abs(dia[0][0] - t[3]) > 0.001 or out < min(t[4], 20.0) - 0.01:
                say(k, f'the shaft is not Ø{t[3]:g} x {t[4]:g} as at the bought motor')
    # magnets in the rotor
    mag = L['magnet']
    v = [float(x) for x in re.findall(r'[\d.]+(?= x|,|$)', shop_name(X, mag).split(', N')[0])][-3:]
    if 'apart' in m:
        if abs(v[2] - m['apart']) > 0.01 or v[0] / 2 > m['rotor'] - m['deep'] - 0.3 or v[1] / 2 <= m['shaft'] / 2:
            say(k, f'ring magnet {v} does not fit between the cups')
        if int(mag['pieces']) != m['units'] or int(L['rotor']['pieces']) != 2 * m['units']:
            say(k, 'the number of cups and ring magnets does not agree with the calculation')
    else:
        n = m['poles'] * m['split']
        long_ = 6.35 if '1/4' in shop_name(X, mag) else v[0]
        if int(mag['pieces']) % n or int(mag['pieces']) / n * long_ > stack + 0.1 or int(mag['pieces']) / n * long_ < 0.7 * stack:  # fmt: skip
            say(k, f"{mag['pieces']} block magnets of {long_:g} do not cover {n:g} flats of {stack:g}")
        if '1/4' not in shop_name(X, mag) and (abs(v[1] - m['block']) > 0.01 or abs(v[2] - m['magnet']) > 0.01):
            say(k, 'the block magnet is not the one of the calculation')


def shop_name(X, r):
    return next((b['item'] for b in X['own_bought'] if b['key'] == r['stock']), '')


def lamination(k, c, m, L, X, say):
    """The outlines for the laser against the calculation."""
    n = {'M42B': 'M42', 'M57B': 'M57', 'M60B': 'M60', 'M20A': 'M20'}.get(k, k)
    if n + '_stator' not in X['dxf']:
        return say(k, 'no outline of its sheets')
    (S, holes), (R, bore) = X['dxf'][n + '_stator'], X['dxf'][n + '_rotor']
    if len(S) != 2 or len(R) != 1:
        return say(k, 'an outline is not closed or missing')
    r = [math.hypot(*p) for p in S[1]]
    q = [math.hypot(*p) for p in R[0]]
    hole = m['rotor'] + m['gap'] if 'gap' in m else m['bore']
    if abs(min(r) - hole) > 0.003 or abs(max(r) - (m['half'] - m['yoke'])) > 0.01:
        say(k, f'bore or slots of the stator sheet are not those of the calculation: {min(r):.3f}, {max(r):.3f}')
    if abs(max(max(p) for p in S[0]) - m['half']) > 0.01:
        say(k, 'the stator sheet has another size outside')
    if 'gap' in m:
        if abs(hole - max(q) - m['gap']) > 0.003:
            say(k, f'the air gap is {hole - max(q):.3f} and not {m["gap"]:g}')
        up = [a > max(q) - 0.01 for a in q]
        if sum(b and not a for a, b in zip(up, up[1:] + up[:1])) != m['pairs']:
            say(k, 'the rotor sheet has another number of teeth')
        in_ = [a < min(r) + 0.01 for a in r]
        if sum(b and not a for a, b in zip(in_, in_[1:] + in_[:1])) != 8 * m['per_pole']:
            say(k, 'the stator sheet has another number of teeth')
        cap = X['pdf'][k].get('rear_cap')
        if cap:
            at = [(h['at']['x'] - cap['size'][0] / 2, h['at']['y'] - cap['size'][1] / 2) for h in cap['rows'] if h['what'].startswith('Ø3.4 for M3')]  # fmt: skip
            if len(holes) != 4 or any(min(math.dist(p[:2], a) for a in at or [(99, 99)]) > 0.05 for p in holes):
                say(k, 'the holes of sheets and rear cap do not stand over each other')
    if not bore or abs(bore[0][2] - m['shaft']) > 0.001:
        say(k, 'the rotor sheet does not fit on the shaft')
    sheet = round(f(X['cell'][c, 'stator']['high']) * 0.96 / 0.35)
    if f'of {sheet} sheets' not in L['stator']['name'] or sheet != int(X['motors'][c]['sheets']):
        say(k, 'the list has another number of sheets than the cell cuts')


def work(k, c, L, X, say):
    """The steps against the way of the cell and the parts."""
    S = [r for r in X['steps'] if r['motor'] == k]
    if not S:
        return say(k, 'nobody says in which order it is put together')
    if [int(r['no']) for r in S] != sorted({int(r['no']) for r in S}):
        say(k, 'its steps are out of order')
    t = ' '.join(' '.join(r.values()) for r in S)
    if '{' in t or '?' in t:
        say(k, 'a step has an empty place')
    way = [r['where'][6:] for r in S if r['where'].startswith('cell: ')]
    cell = [
        s for i, (m, s) in enumerate(X['moves']) if m in (c, f'test {c}') and (not i or X['moves'][i - 1] != (m, s))
    ]
    i = 0
    for s in way:  # every station of the steps comes in the same order in the program of the cell
        while i < len(cell) and cell[i] != s:
            i += 1
        if i == len(cell) and cell:
            say(k, f'the program of the cell does not come to the station {s} in this order')
            break
    for s in ('cut', 'press', 'coat', 'grind', 'wind') + (() if k in ('A15', 'A15L', 'A15G', 'M60S') else ('test',)):
        if s not in way:
            say(k, f'no step at the station {s}')
    WORD = dict(stator='stator', rotor='rotor|core', magnet='magnet', winding='wind', front_cap='front cap|caps|first cap', rear_cap='rear cap|caps', shaft='shaft|screw', front_bearing='bearing', rear_bearing='bearing', wave_washer='wave washer', body_screws='screws|tie rods', encoder='board', sensor_magnet='magnet of the (encoder|sensor)|sensor', holder='holder|sensor', cover='cover', leads='wires|cable', plugs='plug', counter_plate='counter plate', hub='hub', disc='disc', sleeve='sleeve', armature='armature', magnet_body='magnet body', coil='coil', springs='spring', body='body', bush='bush', nut='nut', rod='rod', board='board|sensor', band='band', casting='cast')  # fmt: skip
    low = ' '.join(r['work'] for r in S).lower()
    for n in L:
        if n in WORD and not re.search(WORD[n], low):
            say(k, f'no step puts in the {n.replace("_", " ")}')
    if hasattr(L.get('brake_screws'), 'get'):
        b = next((r for r in X['brakes'] if r['motor'] == k), None)
        if not b or f(b['holds_Nm']) < f(b['needs_Nm']):
            say(k, 'the brake is too weak')
        elif f(b['pull_hot_N']) < 1.15 * f(b['springs_N']):
            say(k, 'the magnet of the brake does not open it when it is hot')
        elif not f(b['pull_N']) > f(b['pull_hot_N']) > f(b['pull_worn_hot_N']):
            say(k, 'the pull of the brake does not fall with heat and wear, so a number is wrong')
        elif f(b['W']) > 9 or f(b['ohm']) < 60:
            say(k, 'the coil of the brake takes too much')
    for g_ in X['own_glue']:
        if k in g_['kinds'].split() and g_['key'] in ('638', 'DP420', '7649') and {'638': '638', 'DP420': 'dp420|epoxy', '7649': 'activator'}[g_['key']]:  # fmt: skip
            if not re.search({'638': '638', 'DP420': 'dp420|epoxy', '7649': 'activator'}[g_['key']], t.lower()):
                say(k, f"the glue {g_['item']} is ordered and in no step")


def order(P, X, say):
    """The order of the first line has every part of every motor, and nothing without a number."""
    O = [r for r in X['order'] if r['group'] == 'own motors']
    for r in O:
        if 'not chosen yet' in r['note'] or r['unit'] == 'sets':
            say('order.csv', f"{r['item']} is a set without part numbers")
            break
    have = C.Counter()
    rolls = {
        r['roll']: r for r in rd(H / 'inputs/by_roll.csv')
    }  # the shop sells the roll, and the motors take pieces of it
    for r in O:
        t = rolls.get(r['item'])
        have[t['item'] if t else r['item']] += f(r['quantity']) * (int(t['per_roll']) if t else 1)
    need, metal, count = C.Counter(), C.Counter(), C.Counter(X['count'])
    for k, n in X['count'].items():
        if k in P and k in headfit.BASE:
            count[headfit.BASE[k]] += n
    for k, n in count.items():
        buy = [r for r in X['replaces'] if r['made'] == k and not r['kind'].endswith(('cell', 'lift', 'shop'))]
        if k not in P:
            if not all(r['first_line'] == 'buy' for r in buy):
                say('order.csv', f'{n} x {k} are to be made, and nobody has drawn one')
            continue
        q = math.ceil(n * (1 + WASTE) - 1e-6)
        for r in P[k].values():
            if r['comes'] in ('bought', 'not drawn yet'):
                need[shop_name(X, r)] += q * int(r['pieces'])
            elif r['stock_mm']:
                metal[r['stock'] + ', stock for own motors'] += q * int(r['pieces']) * f(r['stock_mm']) / 1000
    for n, q in [*need.items(), *metal.items()]:
        if have[n] < q - 0.02:
            say('order.csv', f'{q:g} of {n} are needed, {have[n]:g} are ordered')
        if have[n] > q * 1.05 + 1 + next(
            (int(t['per_roll']) - 1 for t in rolls.values() if t['item'] == n), 0
        ):  # less than one roll is left over
            say('order.csv', f'{q:g} of {n} are needed, {have[n]:g} are too many')
    for g_ in X['own_glue']:
        if any(k in g_['kinds'].split() for k in count) and not have[g_['item']]:
            say('order.csv', f"{g_['item']} is missing")
    # the price of the whole line counts with the same money
    cost = {r['motor']: r for r in X['cost']}
    for r in X['motor_parts']:
        if r['made'] in cost and r['made'] not in ('M60', 'M60B'):
            a, b = (sum(f(q[c]) for c in ('bearings', 'magnets', 'shaft', 'caps', 'electronics', 'brake', 'other')) for q in (r, cost[r['made']]))  # fmt: skip
            if abs(a - b) > 0.05:
                say('motor_parts.csv', f"{r['made']} costs {a:.2f} there and {b:.2f} by its parts")


def test(X):
    base = check(X)
    if base:
        print(f'ownmotorcheck: {len(base)} faults in the files themselves, first: {base[0]}')
    known, missed, tried = set(base), [], 0

    def plant(what, change, word=''):
        nonlocal tried
        Y = copy.deepcopy(X)
        change(Y)
        tried += 1
        new = [b for b in check(Y) if b not in known]
        if not any(word in b for b in new):
            missed.append(what)

    part = lambda Y, k, n: next(r for r in Y['parts'] if r['motor'] == k and r['part'] == n)
    row = lambda Y, k, n, t: next(r for r in Y['pdf'][k][n]['rows'] if re.search(t, r['what']))
    put = lambda k, n, **v: lambda Y: part(Y, k, n).update(v)

    def word(k, n, a, b):
        def go(Y):
            row(Y, k, n, a).update(what=re.sub(a, b, row(Y, k, n, a)['what']))

        return go

    def move(k, n, what, **v):
        def go(Y):
            r = row(Y, k, n, what)
            for c, d in v.items():
                (r['at'] if c in 'xyz' else r)[c] += d

        return go

    def size(k, n, i, d):
        def go(Y):
            Y['pdf'][k][n]['size'][i] += d

        return go

    def line(item, **v):
        def go(Y):
            r = next(r for r in Y['order'] if r['group'] == 'own motors' and r['item'].startswith(item))
            r.update({c: str(float(r[c]) * d) if isinstance(d, float) else d for c, d in v.items()})

        return go

    plant('a bearing without a number', put('M42', 'front_bearing', part_number=''), 'no maker')
    plant('a guess that is called exact', put('M42', 'magnet', price_is='exact', source=''), 'exact price')
    plant('a price of nothing', put('M57', 'encoder', usd_each='0'), 'no price')
    plant('a cap without a sheet', lambda Y: Y['pdf']['M42'].pop('front_cap'), 'no sheet')
    plant('a sheet on another page', put('M42B', 'hub', page='3'), 'no sheet')
    plant('four sleeves in the list, three on the sheet', put('M42B', 'sleeve', pieces='3'), 'pieces')
    plant('steel in the list, aluminium on the sheet', put('M57', 'rear_cap', material='S235'), 'material')
    plant('a blank shorter than the shaft', put('M57', 'shaft', stock_mm='80'), 'blank')
    plant('a board that nobody has drawn, and nobody says so', lambda Y: Y.update(parts=[dict(r, comes='not drawn yet') if (r['motor'], r['part']) == ('A15', 'board') else r for r in Y['parts']], open=[r for r in Y['open'] if r['motor'] != 'A15']), 'not drawn')  # fmt: skip
    plant('a larger bearing in the same seat', put('M42', 'rear_bearing', specification='deep groove ball bearing 6 x 17 x 6, two steel shields'), 'no seat')  # fmt: skip
    plant('a seat without its fit', word('M57', 'front_cap', r'Ø22 N7.*', 'Ø22'), 'no seat')
    plant('both rings pressed in', word('M42', 'rear_cap', r'Ø16 H7', 'Ø16 N7'), 'slide')
    plant('a shaft of 6 mm', word('M42', 'shaft', r'Ø5 h6', 'Ø6 h6'), 'shaft has no')
    plant('a shaft without a fit', word('M42B', 'shaft', r'Ø5 h6.*', 'Ø5'), 'shaft has no')
    plant('a shaft 4 mm too short', size('M42', 'shaft', 2, -4.0), 'shaft ends')
    plant('a shaft that runs into the encoder', size('M57', 'shaft', 2, 3.0), 'shaft ends')
    plant('a seat 1 mm less deep', move('M42', 'front_cap', r'Ø16 N7', a=1.0), 'front bearing')
    plant('a rear seat 2 mm deeper', move('M57', 'rear_cap', r'Ø16 H7', b=2.0), 'rear bearing')
    plant('a washer of another bearing', put('M42', 'wave_washer', stock='wave washer 9'), 'washer')
    plant(
        'a washer that is flat already',
        put('M57', 'wave_washer', specification='three waves, 0.72 high without load, pressed to 0.7 in the motor'),
        'not pressed',
    )
    plant('a pocket too flat for the winding', move('M42', 'front_cap', r'^Ø37\.9', a=0.8), 'pocket')
    plant('screws 5 mm too short', put('M42', 'body_screws', part_number='DIN 912 M3x30'), 'screws')
    plant('screws that stand out in front', put('M57', 'body_screws', part_number='DIN 912 M3x65'), 'screws')
    plant('a hole of the rear cap beside its thread', move('M57', 'rear_cap', r'Ø3.4 for M3', x=0.6), 'miss')
    plant('a front thread 0.5 beside its place', move('M42P', 'front_cap', r'M3-6H', x=0.5), 'square')
    plant('M4 in place of M5 in the front', word('M57', 'front_cap', r'M5-6H', 'M4-6H'), 'square')
    plant('a pilot of 21.5', word('M42', 'front_cap', r'outside Ø22', 'outside Ø21.5'), 'pilot')
    plant('a motor 2 mm longer than its place', lambda Y: next(r for r in Y['front'] if r['motor'] == 'M42B').update(long='83.2'), 'long')  # fmt: skip
    plant('a ring magnet of 3 mm', lambda Y: next(r for r in Y['own_bought'] if r['key'] == 'ring 22x6x1.6').update(item='ring magnet 22 x 6 x 3'), 'ring magnet')  # fmt: skip
    plant('one ring magnet missing', put('M57', 'magnet', pieces='1'), 'number of cups')
    plant('magnets longer than the rotor', put('A15', 'magnet', pieces='16'), 'cover')

    def dent(n, i, s):
        def go(Y):
            P = Y['dxf'][n][0]
            P[i] = [(x * s, y * s) for x, y in P[i]]

        return go

    plant('a rotor sheet 0.05 too large', dent('M42_rotor', 0, 1.0039), 'air gap')
    plant('a stator bore 0.03 too small', dent('M57_stator', 1, 0.9984), 'stator sheet')
    plant('a tooth of the rotor missing', lambda Y: Y['dxf']['M42_rotor'][0].__setitem__(0, [p for p in Y['dxf']['M42_rotor'][0][0] if not (math.hypot(*p) > 12.85 and p[0] > 12.8)]), 'teeth')  # fmt: skip
    plant('holes of the sheets turned to 45 degrees', lambda Y: Y['dxf']['M57_stator'][1].__setitem__(0, (20.6, 20.6, 3.4)), 'over each other')  # fmt: skip
    plant('a rotor sheet for another shaft', lambda Y: Y['dxf']['A15_rotor'][1].__setitem__(0, (0.0, 0.0, 3.0)), 'on the shaft')  # fmt: skip
    plant('winding before the epoxy', lambda Y: [r.update(where='cell: wind' if r['where'] == 'cell: coat' else 'cell: coat') for r in Y['steps'] if r['motor'] == 'M42' and r['where'] in ('cell: coat', 'cell: wind')], 'order')  # fmt: skip
    plant('nobody puts in the wave washer', lambda Y: [r.update(work=r['work'].replace('wave washer into its seat, ', '')) for r in Y['steps'] if r['motor'] == 'M42'], 'wave washer')  # fmt: skip
    plant('no test at the end', lambda Y: Y.update(steps=[r for r in Y['steps'] if (r['motor'], r['where']) != ('M57B', 'cell: test')]), 'test')  # fmt: skip
    plant('a weak brake', lambda Y: Y['brakes'][0].update(holds_Nm='0.4'), 'weak')
    plant('a brake that stays shut when it is hot', lambda Y: Y['brakes'][1].update(pull_hot_N='190'), 'hot')
    plant('a cold pull of 15 N in place of 150', lambda Y: Y['brakes'][0].update(pull_N='15'), 'number is wrong')
    plant('two parts in one place', lambda Y: Y['index'][3].update(clash='rotor:12.0'), 'runs into')
    plant('a set without numbers is back', lambda Y: Y['order'].append(dict(Y['order'][0], group='own motors', item='caps for motor M42', unit='sets', quantity='61', note='price of a set, single part numbers are not chosen yet')), 'set without')  # fmt: skip
    if any(r['item'].startswith('ball bearing') for r in X['order'] if r['group'] == 'own motors'):
        plant('bearings for half of the motors', line('ball bearing 625ZZ', quantity=0.5), 'are needed')
        plant('no bar for the shafts', line('1.4305 round 6, stock', quantity=0.3), 'are needed')
        plant('ten times too many pins', line('pin for the plug', quantity=10.0), 'too many')
        plant('no retaining compound', lambda Y: Y.update(order=[r for r in Y['order'] if not r['item'].startswith('retaining compound 638, 50')]), 'missing')  # fmt: skip
    plant('a kind that nobody has drawn', lambda Y: Y['count'].update(M99=3) or Y['replaces'].append(dict(Y['replaces'][0], made='M99')), 'nobody has drawn')  # fmt: skip
    plant('another price in the sum of the line', lambda Y: Y['motor_parts'][0].update(magnets='1.00'), 'by its parts')
    motorfit.plants(plant)
    headfit.plants(plant, X, (put, word, move, size))
    stripfit.plants(plant, put)
    print(f'ownmotorcheck --test: {tried} planted faults, {tried - len(missed)} noticed' + ('; missed: ' + '; '.join(missed) if missed else ''))  # fmt: skip
    return bool(missed)


def main():
    a = sys.argv
    X = read(a[a.index('--order') + 1] if '--order' in a else None)
    if '--test' in a:
        return test(X)
    bad = check(X)
    for b in bad[:40]:
        print('  ' + b)
    waits = []
    motorfit.small(X, lambda *_: None, waits)
    for w in waits:
        print(f"  waits, {motorfit.WAITS[w.split(':')[0]]}: {w}")
    n = sum(len(v) for v in X['pdf'].values())
    print(f"ownmotorcheck: {len(X['pdf'])} kinds, {len(X['parts'])} parts, {n} sheets read back, {len(X['steps'])} steps, {len(bad)} faults")  # fmt: skip
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
