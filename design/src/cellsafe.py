"""The safety circuit of the four cells: a controller of their own beside the one of the line, its contacts, its wires and its logic.

The controller of the line (Electrical/Safety) has no free input and no free output. Two ways were open: four expansion modules on it, or a second controller of the same make.
The second one costs about the same, leaves the program of the line as it was checked, and dies in a power cut without taking the door locks of the line along.
The line tells it "the line may run" over two contacts that exist: pole 4 of K5 (drops at once) and the row of K1 and K2 (drops 1.5 s later).

Terminals: manual of the MOSAIC, 8540780 rev. 45 of 13/06/2025, page 21 (M1S), page 24 (MI8O2), page 26 (MI8), page 40 and 41 (speed). MV0: data sheet of AutomationDirect.
https://cdn.automationdirect.com/static/manuals/mosaic/manual.pdf https://cdn.automationdirect.com/static/specs/mosaicmv0.pdf
"""

import celldevices
import cellsets

INPUT = {
    'MOSAIC M1S': (17, 19, 21, 23),
    'MI8O2': (17, 19, 21, 23),
    'MI8': (5, 7, 13, 15),
}  # first terminal of each pair
TEST = {'MOSAIC M1S': 13, 'MI8O2': 13, 'MI8': 9}  # first of the four test outputs
OUTPUT = ('MOSAIC M1S', 'MI8O2')
LAST = (
    'Scrap drawer switch',
)  # came after the others and takes what is left, so the inputs of the other cells keep their terminals
# openings that nobody reaches into: power goes when they open and comes back by itself when they shut
AUTO = ('leaf', 'Shutter')
WAY = {
    'Axis': {
        'Shutter switch': 'the shutter to the lift is shut',
        'Axis lift door lock': 'the door of the lift is shut and locked',
    }
}
WARN_S = 5.0  # horn of the line: its two signals may differ for this long at each start
PLUS = {'X24A': 'controller', 'X24B': 'contacts and locks'}  # two fuses behind the supply G0
ZERO = ('X0C', '0')


class Controller:
    """Hands out inputs, outputs and status terminals. Two channels of a pair stand on one module and see different test outputs."""

    def __init__(s, modules):
        s.kind = dict(modules)
        s.pairs = [(m, a, a + 1) for m, k in modules for a in INPUT.get(k, ())]
        s.single = None
        s.outs = [(m, a, a + 1, f) for m, k in modules if k in OUTPUT for a, f in ((5, 7), (9, 11))]
        s.state = [(m, t) for m, k in modules if k in OUTPUT for t in ((12,) if k == 'MOSAIC M1S' else (8, 12))]
        s.used = 0

    def take(s, what, name):
        if not what:
            raise SystemExit(
                f'the safety controller has no terminal left for {name}. Add a module to its set in cellsets.py: MI8 for inputs, MO2 for outputs, at most four of one kind'
            )
        return what.pop(0)

    def pair(s, name):
        s.used += 2
        return s.take(s.pairs, name)

    def one(s, name):
        s.used += 1
        if not s.single:
            m, a, b = s.take(s.pairs, name)
            s.single = [(m, a), (m, b)]
        return s.single.pop(0)

    def tests(s, pair):
        """Test outputs 1 and 2 for the first pair of a module, 3 and 4 for the second, and so on."""
        m, a, _ = pair
        k = TEST[s.kind[m]] + 2 * (INPUT[s.kind[m]].index(a) % 2)
        return (m, str(k)), (m, str(k + 1))


def design(cells, setting, set_=cellsets.CELLS):
    """cells: {name: Cell with .devices}. Returns (common rows, {cell: rows}, contacts, logic, outputs). A row: (device, terminal, device, terminal, cable or '', mm2, use)."""
    ctl = Controller(set_.modules)
    W, K, L = {c: [] for c in ('', *cells)}, {c: [] for c in ('', *cells)}, {c: [] for c in ('', *cells)}
    strip = dict(n=0)

    def x():
        strip['n'] += 1
        return 'XA', str(strip['n'])

    def w(c, a, b, use, cable='', mm2=None):
        W[c].append((*a, *b, cable, mm2 or (0.5 if cable else 1.0), use))

    def chain(c, start, items, end, use, mm2=None):
        """Contacts in a row over the strip XA. items: (device, terminal, terminal, cable)"""
        here = x()
        w(c, start, here, use, mm2=mm2)
        for d, a, b, cable in items:
            w(c, here, (d, a), use, cable, mm2)
            here = x()
            w(c, (d, b), here, use, cable, mm2)
        w(c, here, end, use, mm2=mm2)

    plus = lambda p: (p, '+')
    kinds = {c: {d['name']: d for d in cells[c].devices if d['safety'] == 'yes'} for c in cells}

    # common: supply, stop buttons, signals of the line
    for m, k in set_.modules:
        w('', plus('X24A'), (m, '1'), f'supply of {m}')
        w('', (m, '4'), ZERO, f'supply of {m}')
    for n, m in enumerate(
        m for m, k in set_.modules if k == 'MI8O2'
    ):  # node number among modules of one kind, manual page 39
        for bit, t in ((1, '2'), (2, '3')):
            if n & bit:
                w('', (m, '1'), (m, t), f'node number {n} of {m}')
    stop = ctl.pair('stop buttons')
    halts = [(c, d) for c in cells for d in kinds[c] if d.startswith('Stop button')]
    for k, t in enumerate(ctl.tests(stop)):
        a, b = ('11', '12') if not k else ('21', '22')
        chain(
            '',
            t,
            [(f'{c} {d}', a, b, f'WS {c}{d[11:]}') for c, d in halts],
            (stop[0], str(stop[1 + k])),
            f'stop buttons, chain {"AB"[k]}',
        )
    for c, d in halts:
        for a, b in (('11', '12'), ('21', '22')):
            K[''].append((f'{c} {d}', a, b, 1, f'{c} {d}'))
    e = [f'{stop[0]}:{stop[i]}' for i in (1, 2)]
    L[''].append(('ES', 'E-STOP', ' '.join(e), 3, 'ms filter', 'no stop button of a cell pressed'))
    if set_.line:
        line = ctl.pair('signals of the line')
        w('', plus('X24B'), ('power K5', '41'), 'the line may run, contact 1', 'WK5')
        w('', ('power K5', '44'), (line[0], str(line[1])), 'the line may run, contact 1', 'WK5')
        w('', ('power K2', '14'), (line[0], str(line[2])), 'the line may run, contact 2', 'WK2')
        w('', ('power X0V', '0'), ZERO, 'one zero for both controllers, on earth in the power cabinet only', 'WK2', 1.5)
        K[''] += [('power K5', '41', '44', 1, 'line'), ('power K2', '13', '14', 1, 'line')]
        q = [f'{line[0]}:{line[i]}' for i in (1, 2)]
        L[''] += [
            ('DIFF', 'XOR', ' '.join(q), '', '', 'the two signals of the line differ'),
            ('LATE', 'DELAY rising edge', 'DIFF', WARN_S + 3, 's', 'they differ for longer than the horn of the line sounds'),  # fmt: skip
            ('LBAD', 'SR FLIP FLOP', 'LATE', '', '', 'one of them hangs. Only switching the supply off clears this'),
            ('LGOOD', 'NOT', 'LBAD', '', '', ''),
            ('LINE', 'AND', ' '.join(q) + ' LGOOD', '', '', 'doors of the line shut, no stop there, no smoke, horn is over'),  # fmt: skip
        ]

    codes = {}  # which springs belong to a channel at each hatch
    for r in celldevices.rd('inputs/cell_codes.csv'):
        codes[int(r['hatch']), int(r['channel'])] = (r['spring_a'], r['spring_b'])

    # pairs first, so that every pair stands on one module
    inputs = {}
    for c in cells:
        have = kinds[c]
        locks = [d for d in have if have[d]['kind'] == 'lock' and 'guard locking' in have[d]['item'] + have[d]['note']]
        hatch = [d for d in have if d.startswith('Contact board')]  # six springs at each hatch
        other = [d for d in have if have[d]['kind'] == 'lock' and d not in locks + hatch]
        inputs[c] = dict(locks=locks, groups=[[d] for d in locks] + ([hatch] if hatch else []) + [[d] for d in other])
        inputs[c]['pairs'] = [None if g[0] in LAST else ctl.pair(f'{c} {g[0]}') for g in inputs[c]['groups']]
        if not set_.line:  # what comes later moves no terminal of the cells before it
            inputs[c]['reset'], inputs[c]['open'] = ctl.one(f'{c} reset'), ctl.one(f'{c} open button')
            inputs[c]['seen'] = ctl.one(f'{c} seen button') if 'Seen button' in have else None
    for c in cells:
        have = kinds[c]
        I = inputs[c]
        if set_.line:
            I['reset'] = ctl.one(f'{c} reset')
        I['buttons'] = sorted(d for d in have if d.startswith('Open button'))
        if set_.line:
            I['open'] = ctl.one(f'{c} open button') if I['buttons'] else None
        # the lock whose hatch stands nearest to the button. The button names the lock or the hatch itself
        names = [have[b]['near'] for b in I['buttons']]
        I['locks'].sort(key=lambda d: min((names.index(n) for n in (have[d]['near'], d.removesuffix(' lock')) if n in names), default=9))  # fmt: skip
        if len(I['buttons']) != len(I['locks']):
            raise SystemExit(f'{c}: {len(I["locks"])} locks need as many open buttons in inputs/cell_added.csv, there are {len(I["buttons"])}')  # fmt: skip

    for c in cells:
        I = inputs[c]
        I['pairs'] = [q or ctl.pair(f'{c} {g[0]}') for g, q in zip(I['groups'], I['pairs'])]

    out, seen = {}, {}
    for n, letter, c in zip(set_.numbers, set_.letters, cells):
        I, have, p = inputs[c], kinds[c], letter + '_'
        k = [f'K{n}{i}' for i in range(1, 6)]
        out[c] = dict(power=k[:2], unlock=[], beam=[], may=k[4], locks=I['locks'], inputs=I)
        good, gates = ['ES'], {}
        for g, pair in zip(I['groups'], I['pairs']):
            lock = g[0] in I['locks']
            name = (
                p + 'HATCHES'
                if len(g) > 1
                else p + g[0].upper().replace(' LOCK', '').replace(' SWITCH', '').replace(' ', '')
            )
            gates[g[0]] = name
            for i, t in enumerate(ctl.tests(pair)):
                a, b = (('door 1', 'door 2') if not i else ('bolt 1', 'bolt 2')) if lock else (f'{i + 1}1', f'{i + 1}2')
                ends = {d: codes[j, i + 1] if d.startswith('Contact board') else (a, b) for j, d in enumerate(g, 1)}
                chain(
                    c,
                    t,
                    [(d, *ends[d], f'WB {d}') for d in g],
                    (pair[0], str(pair[1 + i])),
                    f'{g[0] if len(g) == 1 else "four hatches"}, channel {i + 1}',
                )
                K[c] += [(d, *ends[d], 1, d + (' bolt' if lock and i else '')) for d in g]
            what = (
                'hatch shut (door contact) and bolt in (lock contact)'
                if lock
                else 'every hatch shut' if len(g) > 1 else have[g[0]]['note'].split('. ')[0]
            )
            L[c].append((name, 'E-GATE', f'{pair[0]}:{pair[1]} {pair[0]}:{pair[2]}', 3, 'ms filter', what))
        r, o = I['reset'], I['open']
        beam = list(gates.values())  # only used in the cell of the laser: every switch of its box
        zero = []
        if 'Wheel speed sensor 1' in have:
            small = gates['Small wheel switch']
            lo, hi, z = (setting(c, q) for q in ('large_rpm_max', 'small_rpm_max', 'zero_Hz'))
            L[c] += [
                (
                    p + 'SPEED',
                    'SPEED CONTROL',
                    f'A14:7 A14:11 {small}',
                    f'{lo:g}/{hi:g}',
                    '1/min',
                    'wheel under its limit. The higher limit only with the cover of the small wheel on',
                ),
                (p + 'ZERO', 'STAND STILL', 'A14:7 A14:11', z, 'Hz', 'the wheel stands'),
            ]
            good.append(p + 'SPEED')
            zero = [p + 'ZERO']
            for i, t in ((1, (5, 6, 7)), (2, (9, 10, 11))):
                d = f'Wheel speed sensor {i}'
                for a, b in zip(t, ('+', '-', 'out')):
                    w(c, ('A14', str(a)), (d, b), d, f'WB {d}', 0.34)
        good += [v for d, v in gates.items() if d != 'Small wheel switch' and not any(a in d for a in AUTO)]
        if c in WAY:  # two openings in a row lead to this cell, and one of them has to be shut
            here = [seen[d] for d in WAY[c]]
            L[c].append((p + 'WAY', 'OR', ' '.join(here), '', '', ' or '.join(WAY[c].values())))
            good.append(p + 'WAY')
        seen |= gates
        far = I.get('seen')
        if (
            far
        ):  # one opening lies out of sight of the reset button: who shuts it confirms there, and that holds until it opens again
            shut = next(v for d, v in gates.items() if have['Seen button']['near'] in (d, d.removesuffix(' lock')))
            chain(
                c,
                plus('X24B'),
                [('Seen button', '13', '14', 'WR 2')],
                (far[0], str(far[1])),
                'nobody reaches in at the hatch',
            )
            K[c].append(('Seen button', '13', '14', 0, 'Seen button'))
            L[c].append((p + 'SEEN', 'USER RESTART MONITORED', f'{shut} {far[0]}:{far[1]}', '', '', 'the button at the hatch was pressed and let go after it was shut'))  # fmt: skip
            good.append(p + 'SEEN')
        auto = [v for d, v in gates.items() if 'Shutter' in d]
        may = [p + 'RST', *(['LINE'] if set_.line else []), *auto]
        if o:
            chain(
                c,
                plus('X24B'),
                [(b, '11', '12', f'WO {b}') for b in I['buttons']],
                (o[0], str(o[1])),
                'open button not pressed',
            )
            for b in I['buttons']:
                K[c] += [(b, '11', '12', 1, b), (b, '13', '14', 0, b)]
            good.append(f'{o[0]}:{o[1]}')
        L[c] += [
            (p + 'OK', 'AND', ' '.join(good), '', '', 'nothing speaks against a start'),
            (p + 'RST', 'USER RESTART MONITORED', f'{p}OK {r[0]}:{r[1]}', '', '', 'the blue button was pressed and let go after that'),  # fmt: skip
            (p + 'RUN', 'AND', ' '.join(may if len(may) > 1 else [*may, 'ES']), '', '', 'the cell may run'),
            (p + ('COAST' if zero else 'POWER'), 'DELAY falling edge', p + 'RUN', setting(c, 'coast_s'), 's', 'the drives brake under control before power goes'),  # fmt: skip
        ]
        if zero:
            L[c].append((p + 'POWER', 'AND', f'{p}COAST {p}SPEED', '', '', 'a wheel that is too fast loses power at once, without that delay'))  # fmt: skip
        m, a, b, f = ctl.take(ctl.outs, f'{c} contactors')
        for t, q in ((a, k[0]), (b, k[1])):
            w(c, (m, str(t)), (q, 'A1'), f'coil {q}')
            w(c, (q, 'A2'), ZERO, f'coil {q}')
        w(c, plus('X24B'), (k[0], '21'), 'both contactors open')
        w(c, (k[0], '22'), (k[1], '21'), 'both contactors open')
        w(c, (k[1], '22'), (m, str(f)), 'both contactors open')
        L[c].append((p + 'KF', 'OSSD DOUBLE', f'{m}:{a} {m}:{b} {p}POWER {m}:{f}', 0.3, 's external K delay', f'outputs of {k[0]} and {k[1]}, their mirror contacts on terminal {f}. The value is its ERROR OUT'))  # fmt: skip
        K[c] += [(q, a_, b_, rest, q) for q in k[:2] for a_, b_, rest in (('13', '14', 0), ('21', '22', 1))]
        before_reset = plus('X24B')
        m, a, b, f = ctl.take(ctl.outs, f'{c} second pair')
        for t, q in ((a, k[2]), (b, k[3])):
            w(c, (m, str(t)), (q, 'A1'), f'coil {q}')
            w(c, (q, 'A2'), ZERO, f'coil {q}')
        if I['locks']:
            out[c]['unlock'] = k[2:4]
            w(c, plus('X24B'), (k[2], '11'), 'both lock relays dropped out')
            w(c, (k[2], '12'), (k[3], '11'), 'both lock relays dropped out')
            w(c, (k[3], '12'), (m, str(f)), 'both lock relays dropped out')
            before_reset = (k[3], '12')
            L[c] += [
                (p + 'OFF', 'NOT', p + 'POWER', '', '', ''),
                (p + 'STILL', 'DELAY rising edge', p + 'OFF', setting(c, 'wait_s'), 's', 'longer than anything runs down without a brake'),  # fmt: skip
                (p + 'ASK', 'NOT', f'{o[0]}:{o[1]}', '', '', 'the open button is held'),
                (p + 'GOOD', 'NOT', p + 'KF', '', '', 'both contactors have really opened'),
                (p + 'FREE', 'AND', ' '.join([p + 'STILL', p + 'ASK', p + 'GOOD', *zero, *auto]), '', '', 'the locks may get current'),  # fmt: skip
                (p + 'UF', 'OSSD DOUBLE', f'{m}:{a} {m}:{b} {p}FREE {m}:{f}', 0.3, 's external K delay', f'outputs of {k[2]} and {k[3]}'),  # fmt: skip
            ]
            for q in k[2:4]:
                K[c] += [(q, '11', '12', 1, q), (q, '21', '24', 0, q)]
            u = 'current for the solenoids: contactors, button, two relays, then a cable of its own'
            one = len(I['locks']) == 1
            if one:  # the button before the relays: a short in its cable meets two open contacts
                b = I['buttons'][0]
                chain(c, (k[1], '22'), [(b, '13', '14', f'WO {b}')], (k[2], '21'), u)
            else:
                w(c, (k[1], '22'), (k[2], '21'), u)
            w(c, (k[2], '24'), (k[3], '21'), u)
            before = None
            for b, d in zip(I['buttons'], I['locks']):
                if one:
                    y = x()
                    w(c, (k[3], '24'), y, u)
                else:  # each hatch has its button, behind the relays, so in a cable of its own with an earthed screen
                    y, z = x(), x()
                    w(c, before or (k[3], '24'), y, 'jumper between two terminals' if before else u)
                    before = y
                    w(c, y, (b, '13'), u, f'WY {b}')
                    w(c, (b, '14'), z, u, f'WY {b}')
                    y = z
                z = x()
                w(c, y, (d, 'E1'), f'solenoid of {d}, alone in a cable with earthed screen', f'WY {d}')
                w(c, (d, 'E2'), z, f'solenoid of {d}, zero', f'WB {d}')
                w(c, z, ZERO, f'solenoid of {d}, zero')
        else:
            out[c]['beam'] = k[2:4]
            w(c, plus('X24B'), (k[2], '21'), 'both laser contactors open')
            w(c, (k[2], '22'), (k[3], '21'), 'both laser contactors open')
            w(c, (k[3], '22'), (m, str(f)), 'both laser contactors open')
            L[c] += [
                (p + 'BEAM', 'AND', ' '.join([p + 'RUN', *beam]), '', '', 'the laser may have mains: box shut'),
                (p + 'LF', 'OSSD DOUBLE', f'{m}:{a} {m}:{b} {p}BEAM {m}:{f}', 0.3, 's external K delay', f'outputs of the laser contactors {k[2]} and {k[3]}, without any delay'),  # fmt: skip
            ]
            K[c] += [(q, a_, b_, rest, q) for q in k[2:4] for a_, b_, rest in (('13', '14', 0), ('21', '22', 1))]
        m, t = ctl.take(ctl.state, f'{c} may run')
        w(c, (m, str(t)), (k[4], 'A1'), 'the cell may run, for the program')
        w(c, (k[4], 'A2'), ZERO, 'the cell may run, for the program')
        L[c].append((p + 'ST', 'STATUS', f'{m}:{t} {p}RUN', '', '', f'relay {k[4]}. It drops at once, so the program stops the axes while power is still on'))  # fmt: skip
        K[c].append((k[4], '11', '14', 0, k[4]))
        chain(c, before_reset, [('Reset button', '13', '14', 'WR')], (r[0], str(r[1])), 'reset')
        K[c].append(('Reset button', '13', '14', 0, 'Reset button'))
    free = dict(
        inputs=2 * len(ctl.pairs) + len(ctl.single or []),
        pairs=len(ctl.pairs),
        output_pairs=len(ctl.outs),
        status=len(ctl.state),
        inputs_used=ctl.used,
    )
    return dict(wires=W, contacts=K, logic=L, out=out, free=free, strip=strip['n'])


if __name__ == '__main__':
    S = {(r['cell'], r['key']): float(r['value']) for r in celldevices.rd('inputs/cell_electric.csv') if r['unit'] != 'part'}  # fmt: skip
    for s in cellsets.SETS:
        R = design({c: celldevices.build(c) for c in s.cells}, lambda c, k: S[c, k], s)
        print(R['free'], R['strip'], {c: len(v) for c, v in R['wires'].items()})
        for c in R['logic']:
            for r in R['logic'][c]:
                print(c, r[:5])
