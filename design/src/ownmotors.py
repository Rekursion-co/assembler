"""Workshop papers of the motors that the motor cell makes: a sheet for every part, where every other part is bought, the metal, and the order of the work.

python src/ownmotors.py             writes Motors/made: one PDF for each kind and the tables beside them. Needs FreeCAD, about 5 minutes
python src/ownmotors.py --tables    writes the tables only
python src/ownmotors.py --check     says whether the saved files belong to the newest sizes

The parts stand in ownparts.py, the shop list in Motors/inputs/own_bought.csv, the metal in own_stock.csv, the steps in own_steps.csv, what does not fit in own_open.csv.
ownmotorcheck.py reads all of it back. Nobody has built one of these motors."""

import collections as C, csv, hashlib, io, json, math, os, pathlib, re, subprocess, sys, tempfile

sys.dont_write_bytecode = True
import finish, ownheads, ownparts, sheets

H = pathlib.Path(__file__).resolve().parents[1]
OUT = H / 'Motors/made'
rd = sheets.rd
f = lambda v: float(v or 0)
g = lambda v, n=2: f'{v:.{n}f}'.rstrip('0').rstrip('.') if n else f'{v:.0f}'
SAW = 2.0  # mm that the saw takes from the bar for each piece
FIRST = {
    'mill cell': 'used mill of the workshop',
    'lathe cell': 'bench lathe of the workshop',
}  # who makes it before the cell runs
NAME = {
    'M42': 'Step motor 42 mm',
    'M42B': 'Step motor 42 mm with brake',
    'M42P': 'Step motor 42 mm, flat',
    'M57': 'Step motor 57 mm',
    'M57B': 'Step motor 57 mm with brake',
    'A15': 'Small actuator, 30 mm of stroke',
    'A15L': 'Small actuator with the longer motor, 10 mm of stroke',
    'M60': 'Servo motor 60 mm',
    'M60B': 'Servo motor 60 mm with brake',
    'M60F': 'Fast motor 60 mm',
    'M60S': 'Inside of a spindle motor 60 mm',
    'M36': 'Motor 36 mm, for pump, fan and worm gear',
    'M20': 'Motor 20 mm with hollow shaft',
    'M20A': 'Motor 20 mm for a suction tip, its hollow shaft stands out at both ends',
    'M20F': 'Motor 20 mm with the feed roller of the label head',
    'M20G': 'Worm gear on the motor 20 mm',
    'M36P': 'Vacuum pump on the motor 36 mm',
    'M36A': 'Pump for air and water on the motor 36 mm',
    'M36F': 'Motor 36 mm with fan wheel 108 mm',
    'M36C': 'Fan with frame and filter for the door of a cabinet',
    'M36D': 'Fan and outlet for the narrow end of a cabinet, 45 mm behind a door',
    'V120': 'Exhaust filter for a cabinet, opening 125 x 125',
    'M36B': 'Fan 60 x 60 mm with filter for the cooling inlet of an oven',
    'M36H': 'Fan for the hot air of an oven, motor outside',
    'A15G': 'Gripper with two jaws, 3 mm of stroke each',
}


# ---------------------------------------------------------------- numbers


def bought():
    return {r['key']: r for r in rd('Motors/inputs/own_bought.csv')}


def metal():
    return {r['material']: r for r in rd('Motors/inputs/own_stock.csv')}


def bar(stock):
    """kg and US$ for one metre of a bar, or for one mm of a square blank of sheet as wide as it is long."""
    name = next(k for k in metal() if stock.startswith(k))
    m, form = metal()[name], stock[len(name) :].split()
    v = [float(x) for x in re.findall(r'[\d.]+', ' '.join(form))]
    area = math.pi / 4 * v[0] ** 2 if form[0] == 'round' else v[0] ** 2 if form[0] == 'square' else v[0] * v[-1]
    kg = area * f(m['kg_per_dm3']) / 1000
    return name, kg, kg * f(m['usd_per_kg']), m['price_is']


def blank(p):
    """Length of bar that one piece needs, in mm. A piece of sheet counts as a strip of its own width."""
    stock, long = p['stock']
    return stock, long + SAW


def stock_of(p):
    """Material, kg and US$ of the blank of one made part."""
    if p.get('stock') and p['stock'][1]:
        stock, long = blank(p)
        if ' sheet ' in stock:
            name = stock.split()[0]
            m = metal()[name]
            thick = float(re.search(r'sheet ([\d.]+)', stock)[1]) if name.startswith('NBR') else 1.0
            kg = long**2 * thick * f(m['kg_per_dm3']) / 1e6
            return stock, long, kg, kg * f(m['usd_per_kg']), m['price_is']
        name, kg, usd, is_ = bar(stock)
        return stock, long, kg * long / 1000, usd * long / 1000, is_
    for name in ('PETG', 'ASA'):
        if name in p['what']:
            m = metal()[name]
            kg = p['volume'] * f(m['kg_per_dm3']) * 1e-6 * 1.15
            return name, 0, kg, kg * f(m['usd_per_kg']), 'similar'
    if p.get('wire'):
        usd = next(f(r['usd_per_kg']) for r in rd('Motors/inputs/material.csv') if r['item'] == 'wire')
        return f"wire {p['wire'][0]:g}", 0, p['wire'][1] * 1.15 / 1000, p['wire'][1] * 1.15 / 1000 * usd, 'similar'
    return p['what'], 0, 0.05, 1.5, 'guess'  # epoxy, glass fibre


def volume(ops):
    """Rough volume of a part, only for the printed ones: what is added less what is taken away inside its box."""
    t = 0.0
    for s, o in ops:
        k, *v = o
        if k == 'cyl':
            q = math.pi * v[0] ** 2 * (v[2] - v[1])
        elif k == 'ring':
            q = math.pi * (v[1] ** 2 - v[0] ** 2) * (v[3] - v[2])
        elif k == 'box':
            q = (v[1] - v[0]) * (v[3] - v[2]) * (v[5] - v[4])
        else:
            P = v[0]
            q = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1]))) / 2 * (v[2] - v[1])
        t += s * q
    return max(t, 300.0)


def mine(k, r):
    """A row of steps, glue or open points counts for this kind. An M20A is an M20 with a longer shaft: what is said of the M20 holds for it."""
    K = r['kinds'].split()
    return k in K or k == 'M20A' and 'M20' in K


def kinds():
    B = ownparts.all_kinds()
    for M in B.values():
        for p in M.parts:
            p['volume'] = p.get('mm3') or volume(p['ops']) if 'PETG' in p['what'] or 'ASA' in p['what'] else 0.0
    return B


def pieces():
    """How many of each kind the first line, the other cells and the next motor cell take: {kind: (line, cells, bought)}."""
    out = C.OrderedDict((k, [0, 0, 0]) for k in ownparts.BUILD)
    line = {}
    if (H / 'FirstLine/Making/own_motors.csv').exists():
        line = {r['motor']: int(f(r['pieces'])) - int(f(r.get('for_the_cells'))) for r in rd('FirstLine/Making/own_motors.csv')}  # fmt: skip
    R = rd('Motors/inputs/replaces.csv')
    cells = ('mill cell', 'lathe cell', 'gauge cell', 'axis cell', 'tray lift', 'station slide', 'motor cell', 'shop')
    made = {r['made'] for r in R if r['kind'] not in cells and r['first_line'] != 'buy'}
    line = {k: n for k, n in line.items() if k in made and n}
    for r in R:
        k = r['made']
        if r['first_line'] == 'buy':
            out[k][2] += int(f(r['pieces']))
        elif r['kind'] in cells and r['kind'] not in ('motor cell', 'station slide'):
            out[k][1] += int(f(r['pieces']))
    for k, n in line.items():
        out[k][0] += n
    for r in rd('Motors/inputs/cabinet_air.csv'):  # a filter has no motor, so it does not stand in replaces.csv
        if r['filter']:
            out[r['filter']][0] += int(f(r['filters']))
    return out


def plain(M):
    """True for what we make in the same way but has no motor: the exhaust filter of a cabinet."""
    return getattr(M, 'plain', False)


def base(M):
    """The kind of the finished motor that this one stands on: a pump head stands on an M36. Empty for a motor."""
    return getattr(M, 'base', None)


def words(M):
    """The numbers that the steps and the open points name."""
    k, core = M.kind, ownparts.core(M.kind)
    if base(M) or plain(M):
        return {n: v if isinstance(v, str) else g(v) for n, v in M.said.items()}
    m, q = ownparts.MOTORS[core], ownparts.FRONT.get(core, {})
    own = {r['motor']: r for r in rd('Motors/data/motors.csv')}[core]
    pull = {r['motor']: r for r in rd('Control/cells/pull.csv')}.get(core)
    pc = {r['name']: r['value'] for r in rd('Motors/inputs/process.csv')}
    s = M.said
    x, y = ownparts.body_places(core)[0] if core in ownparts.FRONT else (1, 1)
    w = dict(angle=g(math.degrees(math.atan2(y, x))), claw=ownparts.claw(s['stack']), sheets=s['sheets'], stack=g(s['stack']), turns=g(m['turns']), wire=g(m['wire']), ohm=g(f(own['ohm']), 3), head=g(ownparts.HEAD[core] + 0.5), pull=pull['load_cell_N'] if pull else '?', test=pc['test_s'], shaft=g(m['shaft']))  # fmt: skip
    if core in ownparts.STEP:
        cup, n = round(m['cap'] * ownparts.FILL / ownparts.SHEET), int(2 * m['units'])
        w |= dict(cups=n, cup=cup, foils=n - 1, cap=g(m['cap']), bore=g(2 * (m['rotor'] + m['gap'])), rotor=g(2 * m['rotor']), play=g(2 * m['gap']), place=g(s['front'] + q['shaft']), fewer=s['sheets'] - n * cup)  # fmt: skip
        w['parallel'] = '' if m['parallel'] == 1 else f". {m['parallel']:g} wires side by side"
        w['poles'] = 'The north faces of the two magnets look at each other' if m['units'] > 1 else 'One magnet between two cups, any way round'  # fmt: skip
        front = k == 'M42P'
        w |= dict(frontwave=', the wave washer first' if front else '', rearwave='' if front else 'wave washer into its seat, ')  # fmt: skip
        w |= dict(screw=g(M['body_screws']['screw']['long']), torque=g(M['body_screws']['torque']), brakepins='. MOTOR: 7 and 8 brake' if hasattr(M, 'said_brake') else '', brakecable=' and put the wires of the brake into the motor plug' if hasattr(M, 'said_brake') else '')  # fmt: skip
    else:
        r = math.hypot(m['flat'], m['block'] / 2) + m.get('band', 0)
        rows = M['magnet']['n'] / (m['poles'] * m['split'])
        w |= dict(bore=g(2 * m['bore']), over=g(2 * r + 0.1), gap15=g(m['bore'] - r), row=g(rows), torque=g(M['body_screws'].get('torque', 0)) if k != 'M60S' else '')  # fmt: skip
        w |= dict(stroke=g(s.get('stroke', 0)), push={'A15': 30, 'A15L': 45, 'A15G': 8}.get(k, ''))
    if q:
        w['reach'] = g(math.hypot(q['wide'] / 2, q['wide'] / 2 - q['corner']), 1)
    w['air'] = g(ownparts.GAP)
    if hasattr(M, 'said_brake'):
        b = M.said_brake
        w |= dict(hub='0.1', brake_ohm=f"{b['ohm']:.0f}", brake_M=g(b['M']), brake_screw=g(b['screw']), brake_torque=g(M['brake_screws']['torque']), gap=g(b['gap']), need=g(b['need']))  # fmt: skip
    return w


def fill(t, w):
    return re.sub(r'\{(\w+)\}', lambda m: str(w[m[1]]), t)


# ---------------------------------------------------------------- the tables


def tables(B, page):
    """All tables as {file: rows}. page: {(kind, part): page of its sheet}."""
    shop, n_of = bought(), pieces()
    whole = {r['motor']: r['all'] for r in cost(B)}
    T = C.OrderedDict((k, []) for k in ('parts', 'steps', 'open', 'front', 'work', 'brakes'))
    for k, M in B.items():
        w = words(M)
        for i, p in enumerate(M.parts, 1):
            r = dict(motor=k, no=i, part=p['key'], name=p['name'], pieces=p['n'], comes={'cell': 'motor cell', 'make': 'made', 'buy': 'bought', 'open': 'not drawn yet', 'own': 'our own motor'}[p['how']], material=p['what'], stock='', stock_mm='', maker='', part_number='', specification='', source='', usd_each='', price_is='', sheet=f'Motors/made/{k}.pdf' if (k, p['key']) in page else '', page=page.get((k, p['key']), ''), first=' ', later='', machine_min='', hand_min='')  # fmt: skip
            r['first'] = ''
            if p['how'] in ('buy', 'open'):
                b = shop[p['what']]
                r |= dict(material='', maker=b['maker'], part_number=b['part_number'], specification=b['specification'], source=b['source'], usd_each=b['usd'], price_is=b['price_is'])  # fmt: skip
                r['stock'] = p['what']
            elif p['how'] == 'make':
                s, long, kg, usd, is_ = stock_of(p)
                r |= dict(stock=s, stock_mm=g(long, 1) if long else '', usd_each=f'{usd:.3f}', price_is=is_, first=first(p), later=p['who'], machine_min=g(p['minutes'][0]), hand_min=g(p['minutes'][1]))  # fmt: skip
            elif p['how'] == 'own':
                r |= dict(sheet=f"Motors/made/{p['what']}.pdf", page=1, usd_each=whole[p['what']], price_is='similar')
            else:
                r |= dict(first='motor cell', later='motor cell')
            T['parts'].append(r)
        for r in rd('Motors/inputs/own_steps.csv'):
            if mine(k, r):
                r = {c: fill(v, w) for c, v in r.items() if c != 'kinds'}
                r['with'] = r.pop('with')
                T['steps'].append(dict(motor=k, no=r['no'], where=r['where'], work=r['work'], with_=r['with'], value=r['value'], check=r['check'], minutes=r['minutes']))  # fmt: skip
        for r in rd('Motors/inputs/own_open.csv'):
            if mine(k, r):
                T['open'].append(dict(motor=k, **{c: fill(v, w) for c, v in r.items() if c != 'kinds'}))
        s, q = M.said, ownparts.FRONT.get(ownparts.core(k), {})
        if not base(M) and not plain(M):
            d = ownparts.motor(k)['shaft']
            T['front'].append(dict(motor=k, pilot=q['pilot'][0] if q.get('pilot') else '', pilot_high=q['pilot'][1] if q.get('pilot') else '', holes={True: 'on the axes', False: 'square'}[bool(q.get('axes'))] if q else '', half_pitch=q.get('at', ''), thread=f"M{q['thread']}" if q else 'M4' if k.startswith('A15') else '', shaft=g(d) if q else '', shaft_out=q.get('shaft', ''), wide=q.get('wide', {'A': 15}.get(k[0], 59.6)), long=g(s['long']), long_in_the_table=g(s['table']), screw_in=g(screw_in(M)) if q else ''))  # fmt: skip
        mach = sum(p['minutes'][0] * p['n'] for p in M.parts if p['how'] == 'make' and p['who'] != 'printer')
        print_ = sum(p['minutes'][0] * p['n'] for p in M.parts if p['how'] == 'make' and p['who'] == 'printer')
        hand = sum(p['minutes'][1] * p['n'] for p in M.parts if p['how'] == 'make')
        put = sum(f(r['minutes']) for r in T['steps'] if r['motor'] == k)
        if base(M):  # the motor below it comes from the same hands
            u = next(r for r in T['work'] if r['motor'] == base(M))
            mach, print_, hand, put = (
                a + f(u[c])
                for a, c in (
                    (mach, 'machine_min'),
                    (print_, 'printer_min'),
                    (hand, 'hand_min_parts'),
                    (put, 'hand_min_assembly'),
                )
            )
        a, b, c = n_of[k]
        T['work'].append(dict(motor=k, for_the_line=a, for_the_cells=b, bought_instead=c, machine_min=g(mach), printer_min=g(print_), hand_min_parts=g(hand), hand_min_assembly=g(put), machine_h=g((a + b) * mach / 60, 1), hand_h=g((a + b) * (hand + put) / 60, 1)))  # fmt: skip
        if hasattr(M, 'said_brake'):
            b = M.said_brake
            T['brakes'].append(dict(motor=k, holds_Nm=g(b['holds']), needs_Nm=g(b['need']), springs_N=b['push'], turns=b['turns'], wire=b['wire'], ohm=g(b['ohm'], 1), A=g(b['amps'], 3), W=g(b['watts'], 1), gap=b['gap'], pull_N=g(b['pull'][0.25, 1.0], 0), pull_hot_N=g(b['pull'][0.25, 1.35], 0), pull_worn_N=g(b['pull'][0.35, 1.0], 0), pull_worn_hot_N=g(b['pull'][0.35, 1.35], 0), note='Calculated. Hot: wire at 110 °C. Worn: gap 0.35. Below the force of the springs it does not open'))  # fmt: skip
    for r in T['steps']:
        r['with'] = r.pop('with_')
    T['cost'] = cost(B)
    T['steps'] = [{c: r[c] for c in ('motor', 'no', 'where', 'work', 'with', 'value', 'check', 'minutes')} for r in T['steps']]  # fmt: skip
    return T


GROUPS = dict(bearings='front_bearing rear_bearing wave_washer', magnets='magnet sensor_magnet', shaft='shaft nut rod bush', electronics='encoder board leads plugs pins', brake='counter_plate hub disc lining sleeve armature magnet_body coil springs brake_screws plate_screws', other='band casting')  # fmt: skip


def cost(B):
    """US$ for the parts of one motor in the groups of Motors/inputs/motor_parts.csv, which the price of the whole line is counted with."""
    shop, glue, out = bought(), rd('Motors/inputs/own_glue.csv'), []
    for k, M in B.items():
        t = C.Counter()
        for p in M.parts:
            usd = (
                f(shop[p['what']]['usd'])
                if p['how'] in ('buy', 'open')
                else stock_of(p)[3] if p['how'] == 'make' else 0
            )
            t[
                (
                    'other'
                    if base(M) or plain(M)
                    else next((n for n, w in GROUPS.items() if p['key'] in w.split()), 'caps')
                )
            ] += (p['n'] * usd)
        t['other'] += sum(f(r['usd']) / f(r['serves']) for r in glue if mine(k, r))
        if base(M):
            t.update(
                {n: f(v) for n, v in next(r for r in out if r['motor'] == base(M)).items() if n not in ('motor', 'all')}
            )
        out.append(dict(motor=k, **{n: f'{t[n]:.2f}' for n in ('bearings', 'magnets', 'shaft', 'caps', 'electronics', 'brake', 'other')}, all=f'{sum(t.values()):.2f}'))  # fmt: skip
    return out


def screw_in(M):
    """How far a screw of the machine may go into the front of the motor."""
    k = ownparts.core(M.kind)
    if k == 'M57':
        return M.said['front'] - 0.2
    if k in ('M42', 'M42P'):
        return ownparts.body_tip(k) - 0.2
    return {'M60': 5.0, 'M60F': 6.0, 'M36': 4.0, 'M20': 2.0}[k]


def need(B, count, good):
    """What a shop has to deliver for so many motors: bought parts by their key, bars by their size, glue. count: {kind: motors}, good: 1 + waste."""
    shop, buy, bars, glue = bought(), C.OrderedDict(), C.OrderedDict(), []
    count = C.Counter(count)
    for k, n in list(count.items()):
        if base(B[k]):
            count[base(B[k])] += n
    for k, n in count.items():
        for p in B[k].parts:
            q = math.ceil(n * good - 1e-6) * p['n']
            if p['how'] in ('buy', 'open'):
                r = buy.setdefault(p['what'], dict(shop[p['what']], pieces=0, who=[], name=p['name']))
                r['pieces'] += q
                r['who'].append(f"{q} for {k}")
            elif p['how'] == 'make':
                s, long, kg, usd, is_ = stock_of(p)
                r = bars.setdefault(s, dict(mm=0.0, kg=0.0, usd=0.0, price_is=is_, who=[], parts=0))
                r['mm'] += q * long
                r['kg'] += q * kg
                r['usd'] += q * usd
                r['parts'] += q
                r['who'].append(f"{q} x {p['key'].replace('_', ' ')} {k}")
    for r in rd('Motors/inputs/own_glue.csv'):
        n = sum(math.ceil(n * good - 1e-6) for k, n in count.items() if mine(k, r))
        if n:
            glue.append(dict(r, pieces=math.ceil(n / f(r['serves'])), who=[f'{n} motors']))
    return buy, bars, glue


def order(count, good):
    """The lines of the first line's order for these motors, as first_order.py takes them: [(quantity, price of one, the rest)]."""
    B = kinds()
    buy, bars, glue = need(B, count, good)
    papers = {k: 0 for k in count} | {base(B[k]): 0 for k in count if base(B[k])}
    out, papers = [], ' '.join(f'Motors/made/{k}.pdf' for k in papers)
    for r in [*buy.values(), *glue]:
        more = {}
        if r['how'] == 'ask':
            more['open'] = 'nobody has drawn this part yet: design/Motors/made/open.csv'
        seen = 'search' if 'search result' in r['note'] else 'page' if r['source'] else ''
        out.append((r['pieces'], f(r['usd']), dict(item=r['item'], unit='pieces', what='for the motors that we make', who=', '.join(r['who']), how=r['how'], maker=r['maker'], part_number=r['part_number'], specification=r['specification'], source=r['source'], seen=seen, file='Motors/made/parts.csv', price_is=r['price_is'], note=r['note'], **more)))  # fmt: skip
    for s, r in bars.items():
        metres = r['mm'] / 1000
        n = metres if metres else r['kg']
        out.append((n, r['usd'] / n, dict(item=f'{s}, stock for own motors', unit='m' if metres else 'kg', what=f"{r['parts']} blanks, cut lengths in the table", who=', '.join(r['who']), how='list', maker='filament dealer' if s in ('PETG', 'ASA') else 'rubber dealer' if s.startswith('NBR') else 'plastics dealer' if s.startswith('POM') else 'metal merchant' if metres else '', part_number=s, specification='blanks with 2 mm for the saw, lengths in the column stock_mm', file='Motors/made/parts.csv ' + papers, price_is=r['price_is'], note='The sheets show the finished parts. Our own machines make them')))  # fmt: skip
    return out


# ---------------------------------------------------------------- drawings
TINT = dict(cell=(0.86, 0.89, 0.94), make=(1, 1, 1), buy=(0.93, 0.93, 0.93), open=(1, 0.9, 0.8), own=(0.86, 0.89, 0.94))
LOOK = {'winding': (0.96, 0.84, 0.70), 'magnet': (0.80, 0.80, 0.86), 'coil': (0.96, 0.84, 0.70), 'sensor_magnet': (0.80, 0.80, 0.86), 'diaphragm': (0.45, 0.45, 0.45), 'valve_sheet': (0.45, 0.45, 0.45), 'tyre': (0.6, 0.6, 0.6), 'mat': (0.85, 0.92, 0.80)}  # fmt: skip


def new_page(doc, title, lines):
    page = doc.new_page(width=1190.6, height=841.9)
    sh = page.new_shape()
    sh.insert_text((40, 40), title, fontsize=14, fontname='hebo')
    y = 58
    for t in lines:
        for w in sheets.wrap(t, 250):
            sh.insert_text((40, y), w, fontsize=8)
            y += 11
    return page, sh, y


def rows_of(sh, x, y, head, R, cols, fs=7.0, step=9.6):
    """A table. cols: [(x offset, characters)]. Cells that are too long go on in the next line."""
    for (dx, _), t in zip(cols, head):
        sh.insert_text((x + dx, y), t, fontsize=fs, fontname='hebo')
    y += step + 1
    for r in R:
        W = [sheets.wrap(str(t), n) if t != '' else [''] for t, (_, n) in zip(r, cols)]
        for i in range(max(map(len, W))):
            for (dx, _), w in zip(cols, W):
                if i < len(w) and w[i]:
                    sh.insert_text((x + dx, y), w[i], fontsize=fs)
            y += step
    return y


def cut_page(doc, M, cut, n_of):
    """The motor cut open, each part with its number, and the list of the parts."""
    import fitz
    from shapely.geometry import Polygon

    s = M.said
    a, b, c = n_of
    many = f'{a} for the first line, {b} for the other cells' + (f', {c} are bought instead' if c else '')
    page, sh, y = new_page(doc, f'{M.kind}: {NAME[M.kind]}', [f"Cut through the axis. {'Upper half: along ' + ('y' if M.kind == 'M20G' else 'y, turned by 14 degrees' if M.kind in ownheads.GRILLE else 'x') + '. Lower half: 180 degrees from it. The motor is grey-blue, it has its own papers: ' + str(base(M)) + '.pdf.' if base(M) else 'It is turned by 14 degrees from y, beside the rib in the middle. The sheet of the door is not drawn.' if plain(M) else 'Upper half: through a screw of the motor. Lower half: ' + ('along -y.' if M.kind == 'A15G' else '180 degrees from the x axis.') if M.kind != 'M60S' else 'Only what turns and what drives it: shaft, bearings and housing are parts of the spindle.'} {g(s['long'])} {'deep' if plain(M) else 'long without ' + ('the motor' if base(M) else 'shaft')}. {many}. Calculated only, nobody has built one."])  # fmt: skip
    Z = [p[1] for c_ in cut.values() for h in c_ for w in h for p in w[0]]
    far = max(p[0] for c_ in cut.values() for h in c_ for w in h for p in w[0])
    z0, z1 = min(Z), max(Z)
    k = min(1090 / (z1 - z0), 300 / (2 * far))
    x0, mid = 50 + (1090 - k * (z1 - z0)) / 2, 285
    at = lambda r, z, up: fitz.Point(x0 + (z - z0) * k, mid - (r if up else -r) * k)
    label = {True: [], False: []}
    for key in cut:  # the motor behind the head: its outlines only, no numbers
        if key.startswith('m:'):
            for up, half in zip((True, False), cut[key]):
                for wires in half:
                    for w in wires:
                        sh.draw_polyline([at(r, z, up) for r, z in w])
                    sh.finish(
                        width=0.35, color=(0.35, 0.4, 0.5), fill=TINT['own'], closePath=True, even_odd=True, lineJoin=1
                    )
    for i, p in enumerate(M.parts, 1):
        if p['key'] not in cut:
            continue
        col, best = LOOK.get(p['key'], TINT[p['how']]), None
        for up, half in zip((True, False), cut[p['key']]):
            for wires in half:
                for w in wires:
                    sh.draw_polyline([at(r, z, up) for r, z in w])
                sh.finish(width=0.55, color=(0, 0, 0), fill=col, closePath=True, even_odd=True, lineJoin=1)
                q = Polygon(wires[0], [w for w in wires[1:] if len(w) > 3]).buffer(0)
                if q.area > 0 and (best is None or q.area > best[0] * (1.0 if up else 1.6)):
                    e = q.representative_point()
                    best = (q.area, up, e.x, e.y)
        if best:
            label[best[1]].append((x0 + (best[3] - z0) * k, best[2], i))
    sh.draw_line((x0 - 14, mid), (x0 + k * (z1 - z0) + 14, mid))
    sh.finish(width=0.4, color=(0.45, 0.45, 0.45), dashes='[8 2 1.5 2] 0')
    red = (0.72, 0, 0)
    for up, L in label.items():
        if not L:
            continue
        L.sort()
        pos = sheets.spread([x for x, _, _ in L], 17, 40, 1150) or [x for x, _, _ in L]
        line = mid - far * k - 24 if up else mid + far * k + 24
        for (x, r, i), q in zip(L, pos):
            e = mid - r * k if up else mid + r * k
            sh.draw_circle((x, e), 1.2)
            sh.finish(width=0.4, color=red, fill=red)
            sh.draw_line((x, e), (q, line))
            sh.finish(width=0.35, color=red)
            sh.draw_circle((q, line + (-7 if up else 7)), 7)
            sh.finish(width=0.6, color=red, fill=(1, 1, 1))
            t = str(i)
            sh.insert_text((q - fitz.get_text_length(t, 'helv', 8) / 2, line + (-4.2 if up else 9.8)), t, fontsize=8, color=red)  # fmt: skip
    y = mid + far * k + 56
    shop = bought()
    R = []
    for i, p in enumerate(M.parts, 1):
        b = shop.get(p['what'], {})
        what = f"{b['maker']} {b['part_number']}".strip() if p['how'] in ('buy', 'open') else p['what']
        R.append((i, p['n'], p['name'], {'cell': 'motor cell', 'make': p.get('who', ''), 'buy': 'bought', 'open': 'NOT DRAWN', 'own': 'our own'}[p['how']], what if p['how'] != 'own' else f"{p['what']}, see {p['what']}.pdf"))  # fmt: skip
    half = math.ceil(len(R) / 2)
    cols = [(0, 4), (20, 4), (40, 50), (235, 14), (295, 52)]
    for j, q in enumerate((R[:half], R[half:])):
        rows_of(sh, 40 + j * 560, y, ('No', 'Pcs', 'Part', 'From', 'Material, or maker and number'), q, cols, 7.0, 9.0)
    sheets.foot(sh, None)
    sh.commit()


def sheet_page(doc, M):
    """Outlines of the sheets, with the numbers that a person can measure."""
    import fitz

    k = ownparts.core(M.kind)
    m, s = ownparts.MOTORS[k], M.said
    A, B = ownparts.lamination(k)
    step = k in ownparts.STEP
    T = ['M270-35A, 0.35 mm, with bonding varnish on both sides. Cut from the strip of 62 mm. The outline of the laser stands in Motors/made as DXF, layer CUT, unit mm. It is the finished size: the cell leaves 0.05 on bore and rotor for the wheel.']  # fmt: skip
    page, sh, y = new_page(doc, f'{M.kind}: sheets of stator and rotor', T)
    h = m['half']
    q = 330 / (2 * h)
    for x, P in ((230, A), (600, B)):
        at = lambda p: fitz.Point(x + p[0] * q, 290 - p[1] * q)
        for key in ('outside', 'inside'):
            if P.get(key):
                sh.draw_polyline([at(p) for p in P[key] + P[key][:1]])
        for a, b, d in P['holes']:
            sh.draw_circle(at((a, b)), d / 2 * q)
        sh.finish(width=0.6, closePath=False)
        sh.draw_line(at((-h - 1.5, 0)), at((h + 1.5, 0)))
        sh.draw_line(at((0, -h - 1.5)), at((0, h + 1.5)))
        sh.finish(width=0.25, color=(0.45, 0.45, 0.45), dashes='[8 2 1.5 2] 0')
    sh.insert_text((60, 480), f"Stator: {s['sheets']} sheets, scale {q / sheets.PT:.2g}:1", fontsize=9, fontname='hebo')
    n = f"{int(2 * m['units'])} cups of {round(m['cap'] * ownparts.FILL / ownparts.SHEET)} sheets" if step else f"{s['sheets']} sheets"  # fmt: skip
    sh.insert_text((430, 480), f'Rotor: {n}, same scale', fontsize=9, fontname='hebo')
    D = [('Stack, high', g(s['stack']), '+0.1/-0.2')]
    if step:
        bore = 2 * (m['rotor'] + m['gap'])
        D += [
            ('Outside of the stator, square', g(2 * m['half']), '+/-0.05'),
            ('Corners cut at 45 degrees, leg', g(2 * m['half'] * math.sqrt(0.015), 1), '+/-0.1'),
            ('Bore of the stator, ground, Ø', g(bore), '+0.010/0'),
            ('Teeth on each of 8 poles', g(m['per_pole']), ''),
            ('From tooth to tooth, degrees', '7.2', '+/-0.05'),
            ('Tooth of the stator, wide at the bore', g(m['tooth_stator'] * math.radians(7.2) * bore / 2, 3), '+/-0.02'),  # fmt: skip
            ('Tooth of the rotor, wide outside', g(m['tooth_rotor'] * math.radians(7.2) * m['rotor'], 3), '+/-0.02'),
            ('Teeth, deep', g(m['deep']), '+/-0.03'),
            ('Shoe behind the teeth, thick', g(m['shoe']), '+/-0.05'),
            ('Pole, wide', g(m['pole']), '+/-0.05'),
            ('Bottom of the slot, Ø', g(2 * (m['half'] - m['yoke'])), '+/-0.1'),
            ('Rotor outside, ground, Ø', g(2 * m['rotor']), '0/-0.010'),
            ('Teeth of the rotor', g(m['pairs']), ''),
            ('Bore of the rotor, Ø', g(m['shaft']), '+0.012/0'),
            ('Four holes for the screws, Ø', g(ownparts.CLEAR[3]), '+0.1/0'),
            ('Their places', '  '.join(f'({g(x)}, {g(y)})' for x, y, _ in A['holes']), '+/-0.05'),
        ]
    else:
        D += [
            ('Outside of the stator, Ø', g(2 * m['half']), '+/-0.05'),
            ('Bore of the stator, ground, Ø', g(2 * m['bore']), '+0.015/0'),
            ('Teeth', g(m['slots']), ''),
            ('Tooth, wide', g(m['tooth']), '+/-0.05'),
            ('Mouth of the slot at the bore, straight across', g(m['mouth']), '+/-0.05'),
            ('Shoe, thick', g(m['tip']), '+/-0.05'),
            ('Bottom of the slot, Ø', g(2 * (m['half'] - m['yoke'])), '+/-0.1'),
            ('Flats of the rotor for magnets', g(m['poles'] * m['split']), ''),
            ('Flat to axis', g(m['flat'] - m['magnet']), '0/-0.02'),
            ('Bore of the rotor, Ø', g(m['shaft']), '+0.012/0'),
        ]
    y = rows_of(sh, 60, 502, ('Size', 'mm', 'Tolerance'), D, [(0, 60), (190, 70), (430, 20)], 8, 11)
    N = [
        'Burr below 0.03, on the side of the laser gas. Lay every sheet the same way up.',
        f"Pressed with 2.6 kN between plates of 225 °C until the middle has 200 °C, then 300 s. {s['sheets']} sheets fill {ownparts.FILL:.0%} of the height.",
        'The tolerances of the teeth are the goal of trial P12. They are not proved.',
    ] + (['Teeth of the stator and slots of the rotor: a tooth of the stator stands on the x axis in the middle of its pole.'] if step else [])  # fmt: skip
    y = 502
    for t in N:
        for w in sheets.wrap(t, 88):
            sh.insert_text((770, y), w, fontsize=8)
            y += 11
        y += 3
    sheets.foot(sh, None)
    sh.commit()


def dxf(P):
    """Outline as DXF R12: closed polylines and circles on the layer CUT."""
    L = ['0', 'SECTION', '2', 'ENTITIES']
    for key in ('outside', 'inside'):
        if P.get(key):
            L += ['0', 'POLYLINE', '8', 'CUT', '66', '1', '70', '1', '10', '0.0', '20', '0.0', '30', '0.0']
            for x, y in P[key]:
                L += ['0', 'VERTEX', '8', 'CUT', '10', f'{x:.4f}', '20', f'{y:.4f}', '30', '0.0']
            L += ['0', 'SEQEND', '8', 'CUT']
    for x, y, d in P['holes']:
        L += ['0', 'CIRCLE', '8', 'CUT', '10', f'{x:.4f}', '20', f'{y:.4f}', '30', '0.0', '40', f'{d / 2:.4f}']
    return '\n'.join(L + ['0', 'ENDSEC', '0', 'EOF']) + '\n'


def steps_page(doc, k, S, O):
    """The order of the work and what is open."""
    page, sh, y = new_page(doc, f'{k}: order of the work', ['mm. "cell" is a station of the motor cell, "hand" is a person at the bench. Minutes are hand work and an assumption: nobody has built one.'])  # fmt: skip
    cols = [(0, 4), (26, 24), (125, 62), (365, 46), (550, 46), (735, 74), (1035, 8)]
    head = ('No', 'Where', 'Work', 'With', 'Value', 'Check', 'Min')
    y += 6
    sheets.foot(sh, None)
    for r in S:
        W = [sheets.wrap(str(r[c]), n) if r[c] else [''] for c, (_, n) in zip(('no', 'where', 'work', 'with', 'value', 'check', 'minutes'), cols)]  # fmt: skip
        if y + 9 * max(map(len, W)) > 790:
            sh.commit()
            page, sh, y = new_page(doc, f'{k}: order of the work, continued', [])
            sheets.foot(sh, None)
        y = rows_of(sh, 40, y, head, [[r[c] for c in ('no', 'where', 'work', 'with', 'value', 'check', 'minutes')]], cols, 7, 9) + 2  # fmt: skip
        head = ('',) * 7
        y -= 10
    y += 22
    T = [('What does not fit yet, or waits for an answer', True)] if O else []
    for r in O:
        T.append((f"{r['what']}. {r['why']}. {r['proposal']}.", False))
    for t, bold in T:
        W = sheets.wrap(t.replace('..', '.'), 235)
        if y + 9 * len(W) > 795:
            sh.commit()
            page, sh, y = new_page(doc, f'{k}: open points, continued', [])
            sheets.foot(sh, None)
        for i, w in enumerate(W):
            sh.insert_text((40 if bold else 48, y), ('' if bold or i else '- ') + w, fontsize=8.5 if bold else 7.2, fontname='hebo' if bold else 'helv')  # fmt: skip
            y += 12 if bold else 9.2
        y += 2
    sh.commit()


def B_all():
    return ownparts.all_kinds()


def solids(B, folder):
    """Every part as a solid, and the cuts through them."""
    L = []
    for k, M in B.items():
        x, y = ownparts.body_places(k)[0] if k != 'M60S' and not base(M) and not plain(M) else (1.0, 0.0)
        a = [math.atan2(y, x), math.pi]
        if k in ('M20G', 'A15G'):  # wheel and jaws stand along y
            a = [math.pi / 2 if k == 'M20G' else a[0], -math.pi / 2]
        if k in ownheads.GRILLE:  # the slats show in a cut beside the rib in their middle
            a = [math.radians(76), math.radians(-104)]
        G = [dict(key=f"m:{p['key']}", ops=p['ops']) for p in B_all()[base(M)].parts if p['ops']] if base(M) else []
        L.append(dict(kind=k, ghost=[p['key'] for p in G], far=120.0 if base(M) or plain(M) else 60.0, flat={p['key']: p['flat'] for p in M.parts if p.get('flat')}, parts=[dict(key=p['key'], ops=p['ops']) for p in M.parts] + ([dict(key='m:strip', ops=M.strip)] if M.strip else []) + G, draw=[p['key'] for p in M.parts if p['how'] == 'make' and p['ops']], angles=a))  # fmt: skip
    folder = pathlib.Path(folder)
    n = max(1, min(sheets.WORKERS, 2, len(L)))
    J = []
    for i in range(n):
        (folder / f'list{i}.json').write_text(json.dumps(L[i::n]), encoding='utf-8')
        J.append(subprocess.Popen([sheets.FC, '-B', '-W', 'ignore', str(H / 'src/ownsolids.py'), str(folder / f'list{i}.json'), str(folder), str(folder / f'out{i}.json')], stdout=subprocess.DEVNULL))  # fmt: skip
    R = {}
    for i, j in enumerate(J):
        if j.wait():
            sys.exit('FreeCAD did not build the solids')
        R |= json.loads((folder / f'out{i}.json').read_text())
    bad = [f"{k}: {r['error']}" for k, r in R.items() if 'error' in r]
    if bad:
        sys.exit('; '.join(bad))
    return R


def first(p):
    """Who makes a part before our own cells run. Nothing there grinds a thin shaft to h6, so that one is cut from bought ground bar."""
    return FIRST.get(p['who'], p['who']) + (
        ', from bought ground bar h6' if p['key'] == 'shaft' and p['what'] == ownparts.SUS else ''
    )


def use(M, p):
    who = p['who'] if p['who'] not in FIRST else f"{p['who']}. Until it runs: {first(p)}"
    s = p.get('stock')
    return f"For {'exhaust filter' if plain(M) else 'motor'} {M.kind}. Made by: {who}." + (
        f' Blank: {s[0]}, {g(s[1] + SAW, 1)} long.' if s else ''
    )


def turn(p, S):
    """The steps at the lathe. Where the bar is thicker than the finished part, the general rules of sheets.py do not know it."""
    if p.get('steps'):
        return p['steps']
    m = re.search(r' round ([\d.]+)$', p.get('stock', ('',))[0])
    if m and S:
        S[0] = re.sub(r'round bar Ø[\d.]+', f'round bar Ø{m[1]}', S[0])
        own = [float(v) for v in re.findall(r'Ø([\d.]+)', ' '.join(t for t in S if 'stays as' in t))]
        S = S if own and max(own) >= float(m[1]) else [re.sub(r'^Line (\d+): (.*) stays as the bar comes$', r'Turn line \1 to 0.2 mm over: \2. Then grind it, or finish it with light cuts', t) for t in S]  # fmt: skip
        if any('mm over' in t for t in S) and p['key'] == 'shaft':
            S.append('Measure it only after it has cooled. Hold a magnet to it: it must not stick' if 'C45' not in p['what'] else 'Measure it only after it has cooled')  # fmt: skip
    return S


def book(M, folder, cut, T, n_of):
    """The PDF of one kind. Gives its bytes and the page of each part."""
    import fitz

    k = M.kind
    P = []
    a, b, _ = n_of
    for p in M.parts:
        if p['how'] == 'make' and p['ops']:
            each = math.ceil((a + b) * 1.08) * p['n']
            P.append(dict(key=f"{k}_{p['key']}", kind='motor', mat=p['what'] + ('' if 'ground' in p['what'] or 'turned' in p['what'] or 'print' in p['what'] or p['who'] != 'lathe cell' else ', turned'), qty=f"{p['n']} for each {'filter' if plain(M) else 'motor'}, {each}" if each else f"{p['n']} for each motor. The first line takes none: 0", use=use(M, p), text=p['text'], work=p.get('work', 'Lathe'), file=f'Motors/made/{k}', step=pathlib.Path(folder) / f"{k}_{p['key']}.step"))  # fmt: skip
    G = sheets.geometry(P)
    doc, page = fitz.open(), {}
    cut_page(doc, M, cut, n_of)
    if not base(M) and not plain(M):
        sheet_page(doc, M)
        page[k, 'stator'] = page[k, 'rotor'] = 2
    fits = {}
    for p in P:
        F = G[p['key']]
        R = sheets.rows(F, p['text'] + ' | ' + p['mat'])
        if part_ := M[p['key'][len(k) + 1 :]].get(
            'slats'
        ):  # their faces would fill three pages, the text says it in one line
            R = [r for r in R if not re.search(part_, r['what'])]
        part = p['key'][len(k) + 1 :]
        page[k, part] = sheets.sheet(doc, p, F, R, turn(M[part], sheets.lathe(F, R, p)))
        if (
            p['work'] != 'Lathe'
        ):  # sheets.py writes that word over every list of steps, and these parts never see a lathe
            for i in range(page[k, part] - 1, len(doc)):
                for x in doc[i].get_contents():
                    doc.update_stream(x, doc.xref_stream(x).replace(b'<4c61746865>', b'<%s>' % p['work'].encode().hex().encode()))  # fmt: skip
        fits[part] = [r['what'] for r in R if re.search(r'Ø[\d.]+ [HNGFhgfmnp]\d ', r['what'])]
    steps_page(doc, k, [r for r in T['steps'] if r['motor'] == k], [r for r in T['open'] if r['motor'] == k])
    finish.page(doc)
    doc.set_metadata(dict(title=f'{"Exhaust filter" if plain(M) else "Motor"} {k}', creationDate='', modDate=''))
    n = len(doc)
    return doc.tobytes(garbage=3, deflate=True, no_new_id=True), page, n


def mark(B):
    """Changes with every size and every word that stands on a sheet."""
    t = {k: [(p['key'], p['n'], p['how'], p['what'], p['text'], p['ops'], p.get('flat'), p.get('stock')) for p in M.parts] for k, M in B.items()}  # fmt: skip
    rest = [(H / 'Motors/inputs' / f'own_{x}.csv').read_text(encoding='utf-8') for x in ('steps', 'open', 'bought')]
    # another computer gives a sine another last digit, and that is no change
    calm = lambda x: round(x, 6) + 0.0 if isinstance(x, float) else [calm(q) for q in x] if isinstance(x, (list, tuple)) else {str(k): calm(q) for k, q in x.items()} if isinstance(x, dict) else x  # fmt: skip
    return {k: hashlib.sha256(json.dumps([calm(v), rest]).encode()).hexdigest()[:16] for k, v in t.items()}


def lines(R):
    s = io.StringIO()
    w = csv.DictWriter(s, R[0], lineterminator='\n')
    w.writeheader()
    w.writerows(R)
    return s.getvalue()


def main():
    B = kinds()
    index = OUT / 'index.csv'
    old = rd('Motors/made/index.csv') if index.exists() else []
    if '--check' in sys.argv:
        page = {(r['motor'], r['part']): int(r['page']) for r in old if r['page']}
        T, bad = tables(B, page), []
        bad += [n for n, R in T.items() if R and (OUT / f'{n}.csv').read_text(encoding='utf-8') != lines(R)]
        new = mark(B)
        bad += [f'{k}.pdf' for k in B if {r['mark'] for r in old if r['motor'] == k} != {new[k]}]
        bad += [f'{k}_{x}.dxf' for k, M in B.items() if k == ownparts.core(k) or k[0] == 'A' for x, P in zip(('stator', 'rotor'), ownparts.lamination(k)) if (OUT / f'{k}_{x}.dxf').read_text() != dxf(P)]  # fmt: skip
        print('papers of our own motors: ' + ('old: ' + ', '.join(bad) if bad else f'{len(B)} kinds, all saved files are the newest'))  # fmt: skip
        return bool(bad)
    OUT.mkdir(exist_ok=True)
    page = {(r['motor'], r['part']): int(r['page']) for r in old if r['page']}
    if '--tables' not in sys.argv:
        only = [a for a in sys.argv[1:] if a in B] or list(B)
        T, new, N = tables(B, page), mark(B), pieces()
        keep = {k: [r for r in old if r['motor'] == k] for k in B}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            S = solids({k: B[k] for k in only}, t)
            for k in only:
                bad = [c for c in S[k]['clash'] if not meant(B[k], *c)]
                for c in bad:
                    print(f'{k}: {c[0]} and {c[1]} share {c[2]} mm3')
                raw, P, n = book(B[k], t, S[k]['cut'], T, N[k])
                (OUT / f'{k}.pdf').write_bytes(raw)
                v = S[k]['parts']
                keep[k] = [dict(motor=k, part=p['key'], page=P.get((k, p['key']), ''), mark=new[k], mm3=v[p['key']]['volume'] if p['key'] in v else '', clash=' '.join(f'{b if a == p["key"] else a}:{c}' for a, b, c in bad if p['key'] in (a, b))) for p in B[k].parts]  # fmt: skip
                print(f'{k}.pdf: {n} pages, {len(raw) / 1e6:.2f} MB')
        R = [r for k in B for r in keep[k]]
        index.write_text(lines(R), encoding='utf-8', newline='\n')
        page = {(r['motor'], r['part']): int(r['page']) for r in R if r['page'] != ''}
        for k in B:
            if k == ownparts.core(k) or k[0] == 'A':
                for x, P in zip(('stator', 'rotor'), ownparts.lamination(k)):
                    (OUT / f'{k}_{x}.dxf').write_text(dxf(P), newline='\n')
    for n, R in tables(B, page).items():
        (OUT / f'{n}.csv').write_text(lines(R), encoding='utf-8', newline='\n')
    return False


def meant(M, a, b, v):
    """A screw cuts into the core hole of its thread, as here: that is the thread. Everything else that shares room is a fault."""
    threads = {'body_screws': ('front_cap', 'body'), 'holder_screws': ('rear_cap', 'magnet_body'), 'cover_screws': ('rear_cap', 'magnet_body'), 'brake_screws': ('rear_cap', 'counter_plate'), 'plate_screws': ('rear_cap',), 'nut': ('shaft',), 'motor_screws': ('m:front_cap',), 'upper_disc': ('rod',), 'wedge': ('shaft',), 'lid_screws': ('case',), 'worm': ('wheel',), 'foot_screws': ('inserts',), 'claw_screw': ('claw',)}  # fmt: skip
    return b in threads.get(a, ()) or a in threads.get(b, ())


if __name__ == '__main__':
    sys.exit(main())
