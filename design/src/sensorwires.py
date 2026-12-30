"""Does every analog sensor hang on the voltage that it bears, is its input set to what it gives, and does the control program read it that way?

python src/sensorwires.py          every sensor of all machines, returns 1 if one is wrong
python src/sensorwires.py --test   plants faults of every kind and counts those that the check notices

It reads the written lists (cores.csv, terminals.csv) and compares them with the part numbers (Parts/choice.csv), with what the data sheets say (inputs/analog.csv) and, where
somebody copied the same data sheet a second time, with Parts/found.csv. It shares no code with cores.py, which writes the lists.
"""

import collections as C, contextlib, csv, io, pathlib, re, sys

H = pathlib.Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8')))
RAILS = {'24L+': 24.0, '24S+': 24.0, '12V': 12.0, '5V': 5.0}


def sheets():
    return rd(H / 'inputs/analog.csv')


def load():
    """{(machine, unit): (rows of cores.csv, rows of terminals.csv)}"""
    out = {}
    for p in sorted((H / 'Machines').glob('*/cores*.csv')):
        u = p.stem[-1] if '_' in p.stem else ''
        out[p.parent.name, u] = rd(p), rd(p.with_name(p.name.replace('cores', 'terminals')))
    return out


def parts():
    P = {(r['machine'], r['item']): r['part_number'] for r in rd(H / 'Parts/choice.csv')}
    return lambda m, d: 'PSE541-M5' if d.endswith('Vacuum level') else P.get((m, d), '')


def ranges(L):
    """What the control program writes into the range registers: {(machine, unit, slot): [8 numbers]}. The real class of bus.py makes them."""
    sys.path.insert(0, str(H / 'Control'))
    import bus

    class Line:
        def __init__(s):
            s.baud = 38400

    cfg = {'machines': {m: {'axes': {}, 'watches': [], 'acts': {}} for m, _ in L}}
    old = bus.rd
    bus.rd = lambda p: (
        L[pathlib.Path(p).parent.name, pathlib.Path(p).stem[-1] if '_' in pathlib.Path(p).stem else ''][1]
        if pathlib.Path(p).name.startswith('terminals')
        else old(p)
    )
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            b = bus.Bus(cfg, old(H / 'Control/address.csv'), None, C.defaultdict(Line), maps={})
    finally:
        bus.rd = old
    return {k: q.range for k, q in b.mod.items() if q.kind == 'AI8'}


def faults(L, S, R, part):
    bad, n = [], 0
    sheet = lambda pn: next((s for s in S if s['part'] in pn), None) if pn else None
    for (m, u), (core, term) in L.items():
        rail = [r for r in core if r['wire'] == 'rail']
        joined = {r['rail_terminal'] for r in rail if r['device_terminal'] == '0V'}
        made = {r['rail_terminal'] for r in rail if re.fullmatch(r'G\d+:out\+', r['device_terminal'])}
        for v in {r['rail_terminal'] for r in core if r['wire'] != 'rail'} & {'5V', '12V'} - made:
            bad.append((m, 'no converter', f'{v} is used and nothing makes it'))
        dev = C.OrderedDict()
        for r in core:
            if r['wire'] != 'rail' and r['device'] != 'on the rail':
                dev.setdefault((r['wire'], r['device']), []).append(r)
        for (_, d), rows in dev.items():
            here = [(r, re.fullmatch(r'M(\d+):AI(\d+)([+-]?)', r['rail_terminal'])) for r in rows]
            chans = sorted({(t[1], int(t[2])) for _, t in here if t})
            if not chans or any(r['use'] == 'test point' for r in rows):
                continue  # the scanners make their own voltage, Control/instruments.py
            n += 1
            small = any(r['device_terminal'] == 'position reference' for r in rows)
            s = sheet('L12-') if small else sheet(part(m, d))
            if s is None:
                bad.append((m, 'no data', f'{d}: inputs/analog.csv does not know the part {part(m, d)!r}'))
                continue
            volts = {RAILS[r['rail_terminal']] for r in rows if r['rail_terminal'] in RAILS}
            if not volts or any(not float(s['volts_from']) <= v <= float(s['volts_to']) for v in volts):
                bad.append(
                    (m, 'supply', f"{d}: {sorted(volts)} V, the part takes {s['volts_from']} to {s['volts_to']} V")
                )
            wired = sum(r['device_terminal'] != 'cut off' for r in rows)
            if wired != int(s['wires']) * len(chans):
                bad.append((m, 'wires', f"{d}: {wired} wires for {len(chans)} signals, the part has {s['wires']} each"))
            for slot, ch in chans:
                a = f'M{slot}:AI{ch}'
                ends = {t[3] for _, t in here if t and (t[1], int(t[2])) == (slot, ch)}
                if '+' not in ends or ('-' in ends) == (a + '-' in joined):
                    bad.append((m, 'open input', f'{d}: {a} needs one wire on its plus and one on its minus'))
                t = next((t for t in term if t['slot'] == slot and int(t['channel']) == ch), None)
                want = {'voltage': ('0 to 5 V', 'jumper off', 0), 'current': ('4 to 20 mA', 'jumper on', 3)}[s['input']]
                if not t or t['setting'] != f'{want[0]}, {want[1]}':
                    bad.append(
                        (m, 'setting', f"{d}: {a} is set to {t and t['setting']!r}, the part gives {s['signal']}")
                    )
                got = R.get((m, u, slot))
                if not got or got[ch - 1] != want[2]:
                    bad.append(
                        (
                            m,
                            'range',
                            f'{d}: the program reads {a} with range {got and got[ch - 1]}, the part needs {want[2]}',
                        )
                    )
    return bad, n


def copies(S):
    """The same data sheet, copied twice at different times: both must say the same."""
    bad = []
    for r in rd(H / 'Parts/found.csv'):
        s = next((s for s in S if r['part_number'].startswith(s['part'])), None)
        if not s:
            continue
        v = [
            float(x)
            for x in re.findall(r'\d+(?:\.\d+)?', r['supply'].split('(')[-1] if '(' in r['supply'] else r['supply'])
        ]
        if v and not (abs(min(v) - float(s['volts_from'])) < 0.6 and abs(max(v) - float(s['volts_to'])) < 0.6):
            bad.append(
                (r['part_number'], 'two copies', f"supply {r['supply']} against {s['volts_from']} to {s['volts_to']} V")
            )
        first = ' '.join(re.findall(r'[\d.]+|mA|V', s['signal'])[:3])
        if first not in ' '.join(re.findall(r'[\d.]+|mA|V', r['output'].replace('-', ' '))):
            bad.append((r['part_number'], 'two copies', f"signal {r['output']} against {s['signal']}"))
    return bad


def test(L, S, part):
    """One planted fault of each kind for every sensor that can have it."""
    import copy

    base = {(m, k, t) for m, k, t in faults(L, S, ranges(L), part)[0]}
    seen, sown = 0, 0

    def plant(name, change, kind):
        nonlocal seen, sown
        X = {k: ([dict(r) for r in c], [dict(r) for r in t]) for k, (c, t) in L.items()}
        Y = copy.deepcopy(S)
        if change(X, Y) is False:
            return
        sown += 1
        new = [f for f in faults(X, Y, ranges(X), part)[0] if f not in base] + [f for f in copies(Y)]
        if any(f[1] == kind for f in new):
            seen += 1
        else:
            print('NOT NOTICED:', name)

    def core(m, d, end, **new):
        def change(X, _):
            r = next(r for r in X[m, ''][0] if r['device'] == d and r['device_terminal'].startswith(end))
            r.update(new)

        return change

    def term(m, use, setting):
        def change(X, _):
            next(t for t in X[m, ''][1] if t['use'] == use)['setting'] = setting

        return change

    def lose(m, a, b):
        def change(X, _):
            c = X[m, ''][0]
            c.remove(
                next(r for r in c if r['wire'] == 'rail' and r['device_terminal'] == a and r['rail_terminal'] == b)
            )

        return change

    def sheet(p, **new):
        return lambda _, Y: next(s for s in Y if s['part'] == p).update(new)

    at = {}
    for (m, u), (c, _) in L.items():
        for r in c:
            if (t := re.fullmatch(r'(M\d+:AI\d+)\+', r['rail_terminal'])) and u == '':
                at[m, r['device']] = t[1]
    plant('a 5 V button on 24 V', core('A-Datum-press', 'Load cell', '+', rail_terminal='24L+'), 'supply')
    plant('a 24 V vacuum sensor on 5 V', core('N08', 'Vacuum level', '+', rail_terminal='5V'), 'supply')
    plant(
        'two vacuum sensors on 5 V',
        core('S-Utility-witness', 'Vacuum gauge and flow meter', '1 +', rail_terminal='5V'),
        'supply',
    )
    plant('a small actuator on 24 V', core('N16', 'N16/F8a Pressure servo', '+', rail_terminal='24L+'), 'supply')
    plant('no 5 V converter', lose('A-Datum-press', 'G5:out+', '5V'), 'no converter')
    plant('no 12 V converter', lose('N16', 'G12:out+', '12V'), 'no converter')
    plant('minus of an input left open', lose('N08', '0V', at['N08', 'Vacuum level'] + '-'), 'open input')
    plant(
        'the signal of a force sensor on the minus of its input',
        core('N03', 'loadCell', 'out', rail_terminal=at['N03', 'loadCell'] + '-'),
        'open input',
    )
    plant(
        'a two-wire sensor with a third wire',
        core('N10', 'vision IR', 'cut off', device_terminal='-', rail_terminal='0V'),
        'wires',
    )
    plant(
        'the jumper of a pressure servo set to current',
        term('N16', 'N16/F8a Pressure servo position', '4 to 20 mA, jumper on'),
        'setting',
    )
    plant(
        'the program reads a pressure servo as a current',
        term('N16', 'N16/F8a Pressure servo position', '4 to 20 mA, jumper on'),
        'range',
    )
    plant('the program reads a current as a voltage', term('N10', 'vision IR', '0 to 5 V, jumper off'), 'range')
    plant('a jumper that nobody wrote down', term('N09', 'Extract flow monitor', ''), 'setting')
    plant('a data sheet copied with 5 V', sheet('PSE541', volts_from='5', volts_to='5'), 'two copies')
    plant('a data sheet copied with a current', sheet('PSE541', signal='4 to 20 mA', input='current'), 'two copies')
    plant('a part that nobody looked up', lambda _, Y: Y.remove(next(s for s in Y if s['part'] == 'EE575')), 'no data')
    print(f'sensor wires: planted faults noticed: {seen} of {sown}')
    return seen == sown


def main():
    L, S, part = load(), sheets(), parts()
    bad, n = faults(L, S, ranges(L), part)
    bad += copies(S)
    for b in bad[:20]:
        print(*b, sep=' | ')
    print(f'sensor wires: {n} devices with an analog signal, {len(bad)} wrong')
    ok = not bad
    if '--test' in sys.argv:
        ok = test(L, S, part) and ok
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
