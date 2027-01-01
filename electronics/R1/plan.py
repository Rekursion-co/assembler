"""Lays every core that ends on a bought module today on a pin of R1, for all 59 machine rails. Writes use.csv (each core) and boards.csv (each board).
python plan.py          writes the tables
python plan.py --check  says which of these tables, and of those of price.py, are older than the wires of the machines
python plan.py choice   compares numbers of inputs, outputs and analog channels by the price for the whole factory
"""

import collections, contextlib, csv, io, re, sys

import rails
from plugs import FAMILY, PLUGS, VARIANT

DANGER = r'heater|chuck|(?<!vacuum )pump|cooling|winch|hoist|lift|solenoid| up$| down$| brake$'  # as in design/Control/bus.py: these are renewed every second
HOLD = r'vacuum pump|vacuum valve|valve|gripper| start$| direction$'  # these keep their state when the computer goes silent
FUSED = [n for n in FAMILY if n != 'GND']


class Full(Exception):
    pass


class Board:
    """One R1 with the pins that are still free."""

    def __init__(s, rail, nr, plugs):
        s.rail, s.nr, s.plugs = rail, nr, plugs
        s.free = [(j, i + 1, net) for j in plugs if j not in ('J1', 'J2') for i, net in enumerate(PLUGS[j]) if net]
        s.rows, s.map, s.fuse, s.modes = [], {}, collections.Counter(), {}
        s.vacuum = ''
        s.five = False  # variant M5: no 12 V converter, a link feeds its pins with 5 V
        s.relay = []

    def take(s, test, near=(), amps=0.0):
        got = [p for p in s.free if test(p[2])]
        if not got:
            raise Full
        # the plug of the same device first, then the fuse with the least load
        got.sort(key=lambda p: (p[2] in FUSED and round(s.fuse[p[2]] + amps, 2) > 0.8, p[0] not in near))
        s.free.remove(got[0])
        return got[0]

    def family(s, net):
        return '5V' if s.five and net[:3] == 'V12' else FAMILY.get(net)

    def net(s, family, near=(), amps=0.0):
        p = s.take(lambda n: s.family(n) == family, near, amps)
        s.fuse[p[2]] += amps
        return p


def supply_of(R, load, old):
    """Which of the two feeds an output of today switches."""
    slot, sort, ch, _ = old
    if sort == 'RL':
        return R.com[slot, ch]
    plus = [c['old'] for c in load['cores'] if c['old'] in ('24L+', '24S+')]
    return plus[0] if plus else '24L+'


def lay(R, plugs_of):
    """Gives the boards of one rail. plugs_of(number of inputs needed) names the sockets."""
    slots = [(k, *R.modules[k]) for k in sorted(R.modules) if R.modules[k][0] in rails.OLD]
    if not slots:
        return []
    used = collections.defaultdict(set)
    for e in R.loads:
        for c in e['cores']:
            o = R.old(c['old'])
            if o:
                used[o[0]].add((o[1], o[2]))
    n_di = {k: sum(x[0] == 'DI' for x in used[k]) for k, *_ in slots}
    plugs = plugs_of(sum(n_di.values()))
    room = 4 * sum(j in plugs for j in (f'J{k}' for k in range(12, 20)))
    groups, have = [[]], 0
    for k, *_ in slots:
        if have + n_di[k] > room:
            groups.append([])
            have = 0
        groups[-1].append(k)
        have += n_di[k]
    boards = []
    for nr, g in enumerate(groups, 1):
        b = Board(R.name, nr, plugs)
        b.modules = [(k, *R.modules[k]) for k in g]
        boards.append(b)
    if sum(c['old'] == '5V' for e in R.loads for c in e['cores']) > 4:
        boards[0].five = True
    where = {k: b for b in boards for k, *_ in b.modules}
    chain = [e for e in R.kept]
    if chain:
        b = boards[0]
        b.keep_supply = True
        for net in ('24L+', '0V'):
            p = b.net(net, (), 0.15 * len(chain))
            b.rows.append((p, 'rail', 'module that stays, first of a chain', net, net, 'supply', '', '', '', ''))

    use = uses(R.name, 'setting')

    def loop(o):  # a sensor with 4 to 20 mA, by the wire list, as in bus.py. It needs one of the four inputs with a shunt
        return o[1] == 'AI' and use.get((o[0], o[2]), '').startswith('4 to 20 mA')

    def rank(e):
        kinds = {o[1] for c in e['cores'] if (o := R.old(c['old']))}
        five = any(c['old'] == '5V' for c in e['cores'])
        mA = any(loop(o) for c in e['cores'] if (o := R.old(c['old'])))
        return (
            kinds != set() or e['amps'] < 0.5,
            'AO' not in kinds,
            not mA,
            not five,
            'AI' not in kinds,
            -len(e['cores']),
        )

    for e in sorted(R.loads, key=rank):
        olds = [(c, R.old(c['old'])) for c in e['cores']]
        mine = [o for _, o in olds if o]
        nets = [c for c, o in olds if not o and c['old'] in ('24L+', '24S+', '0V', '12V', '5V')]
        if not mine and not nets:
            continue
        b = where[mine[0][0]] if mine else boards[0]
        text = e['device']
        if re.search('Vacuum level', text):  # the sensor on the board takes its place
            o = next(o for o in mine if o[1] == 'AI')
            b.vacuum = text
            b.map[o[:3]] = ('VAC', 0)
            continue
        near, done, back = [], {}, []
        sinks = [o for o in mine if o[1] == 'DO']
        relays = [o for o in mine if o[1] == 'RL']
        # --- analog
        for o in mine:
            if o[1] == 'AO':
                p = b.take(lambda n: n.startswith('AO'))
                done[o] = p
                b.map[o[:3]] = ('AO', int(p[2][2:]))
                near.append(p[0])
        for o in mine:
            if o[1] == 'AI' and o[3] != '-':
                ao = [p for x, p in done.items() if x[1] == 'AO']
                want = 'AI' + ao[0][2][2:] if ao else None
                order = ['J10', 'J11'] if loop(o) else ['J10', 'J11', 'J9', 'J8', 'J7']
                p = None
                for j in [None] if want else order:
                    try:
                        p = b.take(lambda n: n == want if want else n.startswith('AI') and n in PLUGS[j])
                        break
                    except Full:
                        continue
                if not p:
                    raise Full
                done[o] = p
                b.map[o[:3]] = ('AI', int(p[2][2:]))
                near.append(p[0])
        # --- inputs
        for o in mine:
            if o[1] == 'DI':
                p = b.take(lambda n: n.startswith('DI'), near)
                done[o] = p
                b.map[o[:3]] = ('DI', int(p[2][2:]))
                near.append(p[0])
        # --- outputs
        mains = [o for o in relays if supply_of(R, e, o) not in ('24L+', '24S+')]
        if mains:  # 230 V never comes near the board: one output works the coil of a bought relay
            p, m = b.net('24L+'), b.take(lambda n: re.fullmatch(r'L\d[AB]', n))
            b.modes[m[2][:2]] = 'sink'
            b.map[mains[0][:3]] = ('sink', m[2])
            b.relay.append(text)
            b.rows.append((p, 'rail', f'bought relay for {text}', 'coil +', '24L+', '', '', '', '', ''))
            b.rows.append(
                (
                    m,
                    'rail',
                    f'bought relay for {text}',
                    'coil -',
                    f'M{mains[0][0]}:RL{mains[0][2]}',
                    '',
                    *mod(R, mains[0]),
                )
            )
            continue
        for o in sinks:
            side = supply_of(R, e, o)[2]
            p = half(b, side, near)
            done[o] = p
            b.map[o[:3]] = ('sink', p[2])
        solenoid = relays and all(re.search('solenoid', text, re.I) for _ in relays)
        i = 0
        while i < len(relays):
            o = relays[i]
            side = supply_of(R, e, o)[2]
            if solenoid:  # between plus and a switched output, two of them on one bridge
                p = half(b, side, near)
                done[o] = p
                b.map[o[:3]] = ('sink', p[2])
                back.append(p)
                i += 1
                continue
            pa = b.take(lambda n: re.fullmatch(side + r'\dA', n) and n[:2] not in b.modes)
            pb = b.take(lambda n: n == pa[2][:2] + 'B')
            b.modes[pa[2][:2]] = 'pair'
            done[o] = pa
            b.map[o[:3]] = ('pairA', pa[2][:2])
            brake = i + 1 < len(relays) and len(relays) == 3 and i == 2
            if i + 1 < len(relays) and not brake:  # up and down, on and off: the two directions of one bridge
                done[relays[i + 1]] = pb
                b.map[relays[i + 1][:3]] = ('pairB', pa[2][:2])
                i += 2
            else:
                b.other = getattr(b, 'other', {}) | {e['wire'] + text: pb}
                i += 1
        # --- supply pins of the device
        own_return = getattr(b, 'other', {}).get(e['wire'] + text)
        seen = {}
        for c, o in olds:
            if o and o[3] == '-':
                if any(x['old'] == '0V' for x in e['cores']):
                    continue  # signal minus and 0 V are one point in the device, the core is cut back
                p = b.net('0V', near)
                b.rows.append((p, e['wire'], text, c['end'], c['old'], c['core'], *mod(R, o)))
                continue
            if o:
                p = done[o]
                if e['kind'] == 'rail' and o in seen:
                    continue
                seen[o] = 1
                b.rows.append((p, e['wire'], text, c['end'], c['old'], c['core'], *mod(R, o)))
                continue
            if c['old'] not in ('24L+', '24S+', '0V', '12V', '5V'):
                continue
            if e['kind'] == 'rail':
                if c['old'] in seen:
                    continue  # joined at the far side
                seen[c['old']] = 1
                if c['old'] == '24S+':
                    R.feed.append(c['end'])  # the plus of a heater stays on the feed terminal
                    continue
            net = c['old']
            if solenoid and net == '0V':
                net = '24S+'
            elif net == '0V' and own_return and not any(o[1] == 'DI' for o in mine):
                b.rows.append((own_return, e['wire'], text, c['end'], c['old'], c['core'], '', '', '', ''))
                own_return = None
                continue
            a = 0.0
            if net == '24L+':
                a = 0.02 if relays else e['amps']
            elif net in ('12V', '5V', '24S+'):
                a = e['amps']
            p = b.net(net, near, a)
            b.rows.append((p, e['wire'], text, c['end'], c['old'], c['core'], '', '', '', ''))
    return boards


def mod(R, o):
    kind, adr, line = R.modules[o[0]]
    return line, adr, kind, f'{o[1]}{o[2]}'


def half(b, side, near):
    """An output that pulls to zero. A half used bridge first."""
    open_ = [k for k, m in b.modes.items() if m == 'sink' and k[0] == side]
    for k in open_:
        try:
            return b.take(lambda n: re.fullmatch(k + '[AB]', n))
        except Full:
            pass
    p = b.take(lambda n: re.fullmatch(side + r'\d[AB]', n) and n[:2] not in b.modes)
    b.modes[p[2][:2]] = 'sink'
    return p


def uses(rail, what='use'):
    """What each channel of the old modules works, in the words of design/Machines. The control program picks its dangerous outputs by them. setting: what an analog input is set to."""
    p = rails.D / 'Machines' / (f'N02/terminals_{rail[-1]}.csv' if rail.startswith('N02') else f'{rail}/terminals.csv')
    return {(int(t['slot']), int(t['channel'])): t[what] for t in rails.rd(p)}


def watch(b):
    """For every output of a switching module: does R1 switch it off by itself when the bus is silent? The same words as in bus.py decide."""
    out, use = {}, uses(b.rail)
    for (slot, sort, ch), _ in b.map.items():
        if sort in ('DO', 'RL'):
            name = use.get((slot, ch), '')
            out[slot, sort, ch] = (bool(re.search(DANGER, name, re.I)), name)
    return out


def variant(b):
    v = 'N' if 'J16' in b.plugs else 'M'
    return 'M5' if b.five else v + 'V' * bool(b.vacuum)


def words(b, silence=30):
    """The settings of a board as registers, see core/src/setup.rs. Two for the head, ten for each module."""
    out = [0x5231, silence << 8 | len(b.modules)]
    w = watch(b)
    kinds = {'DIO8': 1, 'RL8': 2, 'AI8': 3, 'AO8': 4}
    half = {f'{f}{i}{h}': (f == 'L') * 8 + 2 * (i - 1) + (h == 'B') for f in 'SL' for i in range(1, 5) for h in 'AB'}
    bridge = {f'{f}{i}': (f == 'L') * 4 + i - 1 for f in 'SL' for i in range(1, 5)}
    for slot, kind, adr, _ in b.modules:
        ch, mask = [0] * 8, 0
        for (sl, sort, c), (how, x) in b.map.items():
            if sl != slot:
                continue
            i = (c - 1) % 8
            if how == 'DI':
                ch[i] |= x
            elif how == 'AI':
                ch[i] |= x
            elif how == 'VAC':
                ch[i] |= 0x40
            elif how == 'AO':
                ch[i] |= (0x40 | x) << 8
            elif how == 'sink':
                ch[i] |= (0x10 | half[x]) << 8
            else:
                ch[i] |= ((0x20 if how == 'pairA' else 0x30) | bridge[x]) << 8
            if w.get((sl, sort, c), (False,))[0]:
                mask |= 1 << i
        out += [kinds[kind] << 8 | adr, *ch, mask]
    return out


def chosen(n):
    return VARIANT['N'] if n > 12 else VARIANT['M']


def every(pick=chosen):
    return [b for R in rails.read() for b in lay(R, pick)]


def table(name, head, rows):
    rails.save(name, head, rows)


def write():
    use, boards, setup = [], [], []
    old = {R.name: R for R in rails.read()}
    all_ = []
    for name, R in old.items():
        bs = lay(R, chosen)
        all_ += bs
        for b in bs:
            v, me = variant(b), f'{b.rail}/{b.nr}'
            for j, pin, net, text in (
                (1, 1, 'L24IN', 'feed 24L+'),
                (1, 2, 'S24IN', 'feed 24S+'),
                (1, 3, 'GND', 'feed 0V'),
                (1, 4, 'GND', 'feed 0V'),
            ):
                use.append(
                    (
                        b.rail,
                        b.nr,
                        v,
                        f'J{j}',
                        pin,
                        net,
                        'feed',
                        'main feed of the rail' if len(bs) == 1 else 'feed terminal of the rail',
                        text,
                        '',
                        '',
                        '',
                        '',
                        '',
                        '',
                    )
                )
            for pin, net, text in (
                (1, 'BUSA', 'bus in A'),
                (2, 'BUSB', 'bus in B'),
                (4, 'BUSA', 'bus out A'),
                (5, 'BUSB', 'bus out B'),
                (3, 'GND', 'screen'),
            ):
                use.append((b.rail, b.nr, v, 'J2', pin, net, 'bus', 'line of the rail', text, '', '', '', '', '', ''))
            for (j, pin, net), wire, dev, end, term, core, line, adr, kind, ch in sorted(
                b.rows, key=lambda r: (int(r[0][0][1:]), r[0][1])
            ):
                use.append((b.rail, b.nr, v, j, pin, net, wire, dev, end, core, term, line, adr, kind, ch))
            for (slot, sort, ch), (how, x) in b.map.items():
                if how == 'VAC':
                    kind, adr, line = R.modules[slot]
                    use.append(
                        (
                            b.rail,
                            b.nr,
                            v,
                            'B1',
                            0,
                            'VAC',
                            'hose',
                            b.vacuum,
                            'hose of 3 mm bore on the sensor',
                            '',
                            f'M{slot}:AI{ch}+',
                            line,
                            adr,
                            kind,
                            f'AI{ch}',
                        )
                    )
            w = watch(b)
            n = collections.Counter(k[0] for k in b.map.values())
            text = ' '.join(f'{kind}@{line}:{adr}' for _, kind, adr, line in b.modules)
            off = ' '.join(f'M{k[0]}:{k[1]}{k[2]}' for k, x in w.items() if x[0])
            gone = [x for x in R.feed] if b.nr == 1 else []
            boards.append(
                (
                    b.rail,
                    b.nr,
                    v,
                    text,
                    n['DI'],
                    n['AI'],
                    n['AO'],
                    sum(m == 'sink' for m in b.modes.values()),
                    sum(m == 'pair' for m in b.modes.values()),
                    int(bool(b.vacuum)),
                    off,
                    ' '.join(f'{k}={a:.2f}' for k, a in sorted(b.fuse.items()) if a),
                    '; '.join(b.relay),
                    '; '.join(gone),
                )
            )
            setup.append((b.rail, b.nr, v, ' '.join(f'{x:04X}' for x in words(b))))
    table(
        'use.csv',
        (
            'rail',
            'board',
            'variant',
            'socket',
            'pin',
            'net',
            'wire',
            'device',
            'device_end',
            'core',
            'old_terminal',
            'line',
            'address',
            'module',
            'channel',
        ),
        use,
    )
    table(
        'boards.csv',
        (
            'rail',
            'board',
            'variant',
            'answers_as',
            'inputs',
            'analog_in',
            'analog_out',
            'bridges_as_two_switches',
            'bridges_for_two_directions',
            'vacuum_sensor',
            'off_when_the_bus_is_silent',
            'amps_on_fuses',
            'bought_relay_for',
            'stays_on_a_feed_terminal',
        ),
        boards,
    )
    table('setup.csv', ('rail', 'board', 'variant', 'words'), setup)
    # every core that ended on a module, a supply terminal or a converter today must have a new end
    done = {(u[0], u[6], u[9], u[10]) for u in use}
    lost, kept = [], 0
    for b in all_:
        b.old = old[b.rail]
    print(
        len(use),
        'pins used,',
        collections.Counter(variant(b) for b in all_),
        'most modules on a board:',
        max(len(b.modules) for b in all_),
    )
    return all_, done, lost, kept


def choice():
    """Total price of parts, bare boards and sockets for several sets of boards. More boards also mean more work for the board house and more spacers: the mean of savings.csv for each board."""
    import price

    now = {r['name']: float(r['value']) for r in rails.rd(rails.HERE / 'savings.csv')}
    work = now['r1.assembly_USD'] / now['boards.all'] + 1.0  # four spacers and screws: guess of parts.csv

    each = price.blocks()
    out = []
    M, N = VARIANT['M'], VARIANT['N']
    di = lambda n: [f'J{12 + k}' for k in range(n // 4)]  # noqa: E731
    no_di = [j for j in M if j not in di(32)]
    options = {
        'chosen: 12 inputs, 8 bridges, 10 analog in, 6 out; N02 has 32 inputs and 4 bridges': lambda n: (
            N if n > 12 else M
        ),
        '16 inputs instead of 12': lambda n: N if n > 16 else no_di + di(16),
        '8 inputs instead of 12': lambda n: N if n > 24 else no_di + di(8),
        'one kind of board with everything': lambda n: no_di + di(32),
        'one kind of board with 12 inputs, N02 gets more boards': lambda n: M,
        '4 analog plugs instead of 5': lambda n: N if n > 12 else [j for j in M if j != 'J9'],
        '2 bridges less for loads that a stop cuts': lambda n: N if n > 12 else [j for j in M if j != 'J6'],
        '2 bridges less for other loads': lambda n: N if n > 12 else [j for j in M if j != 'J4'],
    }
    for name, pick in options.items():
        try:
            bs = every(pick)
        except Full:
            out.append(
                (name, '', '', '', 'a rail does not fit: it would need a second board that shares one old module')
            )
            continue
        usd = sum(each['bare'] + sum(each[j] for j in b.plugs) + each['core'] for b in bs)
        out.append((name, len(bs), round(usd), round(usd + work * len(bs)), ''))
    table('choice.csv', ('set', 'boards', 'USD_parts_and_bare_boards', 'USD_with_assembly_and_spacers', 'note'), out)
    for r in out:
        print(*r, sep=' | ')


if __name__ == '__main__':
    if sys.argv[1:] == ['choice']:
        choice()
    else:
        write()
    if '--check' in sys.argv:
        import price

        with contextlib.redirect_stdout(io.StringIO()):
            price.main()
        print('tables of the rail boards that are old:', ', '.join(rails.STALE) or 'none')
        sys.exit(bool(rails.STALE))
