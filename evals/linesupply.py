"""Does each control rail of the line get the voltages that its parts take, from the right side of the main contactors? A second look at the lists of
electrical.py and cabinets.py, which reads the wires and believes no text in them.

It follows every wire from the main switch through breakers, contactors, supplies and fuses to the clamps of the rail and on to the parts, once with both main
contactors shut and once with each of them open, and compares what arrives with design/inputs/cell_supply.csv. It looks at the lists of the whole line and at
those of the first line.

python linesupply.py          exit code 0 if nothing is wrong
python linesupply.py --test   plants mistakes in copies of the tables, each has to be noticed
"""

import collections as C
import copy
import csv
import pathlib
import re
import sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parents[1] / 'design'
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cellwiring import Joined

LISTS = ('Electrical', 'FirstLine/Electrical')
PART = {
    'DIO8': '26244',
    'AI8': '25821',
    'AO8': '26211',
    'RL8': 'Modbus RTU Relay (D)',
    'ENC2': 'WJ168',
}  # module of the rail: line of cell_supply.csv
OVER = 0.7  # share of all loads that is on at the same moment, supply.py


def rd(p):
    with open(H / p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def num(s):
    return float(s or 0)


def load():
    T = dict(table=rd('inputs/cell_supply.csv'), order=rd('FirstLine/order.csv'), lists={}, rails={})
    for k in LISTS:
        W = rd(f'{k}/Cabinets/connections.csv' if k == 'Electrical' else f'{k}/connections.csv')
        T['lists'][k] = {n: rd(f'{k}/{n}.csv') for n in ('circuits', 'feeds', 'rails')} | dict(wires=W)
    for p in sorted(H.glob('Machines/*/cores*.csv')):
        x = re.search(r'_([A-D])$', p.stem)
        q = p.with_name(p.name.replace('cores', 'terminals'))
        T['rails'][p.parent.name + (f'-{x[1]}' if x else '')] = (rd(p.relative_to(H)), rd(q.relative_to(H)))
    return T


def through(wires, circuits, open_=None):
    """Which voltage stands on which clamp of the cabinets: (net, {top: {(V, kind, name of the circuit)}}). open_: a main contactor that is open."""
    net = Joined()
    name = lambda d: d.removeprefix('power ')
    for w in wires:
        net.join((name(w['from_device']), w['from_terminal']), (name(w['to_device']), w['to_terminal']))
    at = C.defaultdict(set)
    for w in wires:
        at[name(w['from_device'])].add(w['from_terminal'])
        at[name(w['to_device'])].add(w['to_terminal'])
    for d, S in at.items():
        if re.match(r'(FB|Q):|R\d+$', d):
            net.join((d, '1'), (d, '2'))
            net.join((d, 'N'), (d, "N'"))
        if d in ('Q0', 'F0'):
            for a in '1357':
                net.join((d, a), (d, str(int(a) + 1)))
        if d == 'Z1':
            for a in ('L1', 'L2', 'L3', 'N'):
                net.join((d, a), (d, a + "'"))
        if d in ('K1', 'K2') and d != open_:
            for a, b in (('1/L1', '2/T1'), ('3/L2', '4/T2'), ('5/L3', '6/T3')):
                net.join((d, a), (d, b))
        if re.match(r'F\d+$', d) and d != 'F0':
            for t in S:
                if t.isdigit():
                    net.join((d, '+'), (d, t))
    V = C.defaultdict(set)
    for a in ('L1', 'L2', 'L3'):
        V[net.top(('X0', a))].add((230.0, 'AC', ''))
    for c in circuits:  # a supply works while its input has 230 V
        g = f"G:{c['circuit']}"
        if g in at and V.get(net.top((g, 'L'))):
            V[net.top((g, '+V'))].add((num(c['supply'].split()[0]), 'DC', c['circuit']))
    return net, V


def rail(cores):
    """The wires on one rail, with what its converters give: a net whose clamps are named as in cores.csv."""
    net = Joined()
    for r in cores:
        if r['device'] == 'on the rail':
            net.join(r['device_terminal'], r['rail_terminal'])
    return net


def check(T):
    bad = []
    need = {r['part']: r for r in T['table'] if r['role'] == 'takes'}
    bought = {}  # which type of the temperature controller is ordered for which rail
    for r in T['order']:
        if r['part_number'].startswith('TK4S'):
            for m, n in re.findall(r'([A-Z][\w-]*) (\d+)', r['who']):
                bought.setdefault(m, []).extend([r['part_number']] * int(n))
    for k, L in T['lists'].items():
        say = lambda s: bad.append(f'{k}: {s}')
        state = {o: through(L['wires'], L['circuits'], o) for o in (None, 'K1', 'K2')}
        ring = {o: C.defaultdict(set) for o in state}  # voltages that arrive at the clamps of the rails
        zero = {}
        for w in L['wires']:
            for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
                if d.startswith('rail '):
                    zero[d[5:], t] = state[None][0].top((d, t))
                    for o, (net, V) in state.items():
                        ring[o][d[5:], t] |= {x[:2] for x in V.get(net.top((d, t)), ())}
        for r in L['rails']:
            m = r['rail']
            if m not in T['rails']:
                say(f'{m} has no list of its cores')
                continue
            cores, terms = T['rails'][m]
            net = rail(cores)
            there = {r[t] for r in cores for t in ('device_terminal', 'rail_terminal')}
            live = {}
            for o in state:
                live[o] = C.defaultdict(set)
                for (a, t), v in ring[o].items():
                    if a == m:
                        live[o][net.top(t)] |= v
            for top, v in live[None].items():
                if len(v) > 1:
                    say(f"rail {m}: {' and '.join(f'{x[0]:g} V {x[1]}' for x in sorted(v))} meet")
            kinds = [p for p in bought.get(m, [])]
            slots = sorted({(int(t['slot']), t['terminal'].split(' ')[0]) for t in terms})
            for i, kind in slots:
                part = kinds.pop(0) if kind == 'TC1' and kinds else PART.get(kind)
                if kind == 'TC1' and not part:
                    say(f'rail {m}: nobody has ordered its temperature controller in place {i}')
                if part not in need:
                    continue
                q = need[part]
                plus = [t for t in ('+', 'L') if f'M{i}:{t}' in there]
                got = {x for t in plus for x in live[None][net.top(f'M{i}:{t}')]}
                fits = [x for x in got if num(q['volts_from']) <= x[0] <= num(q['volts_to']) and x[1] == q['current']]
                if got and not fits or not got:
                    has = ', '.join(f'{x[0]:g} V {x[1]}' for x in got) or 'nothing'
                    say(
                        f"rail {m}: {kind} in place {i} is a {part} and gets {has}, it takes {q['volts_from']} to {q['volts_to']} V {q['current']}"
                    )
                for o in ('K1', 'K2'):
                    if got and not all(live[o][net.top(f'M{i}:{t}')] for t in plus):
                        say(f'rail {m}: {kind} in place {i} goes dark in a stop, when {o} opens')
                if (
                    'L' in plus
                ):  # both of its wires come from one breaker, or a residual current device trips for nothing
                    a, b = (
                        (t, n)
                        for t, n in (
                            (next((c for (x, c) in zero if x == m and net.top(c) == net.top(f'M{i}:{e}')), None), e)
                            for e in 'LN'
                        )
                    )
                    if None in (a[0], b[0]) or a[0].split(':')[0] != b[0].split(':')[0]:
                        say(f'rail {m}: L and N of place {i} come from two circuits')
            for r_ in cores:  # what a stop has to switch off
                t = r_['rail_terminal']
                hot = (
                    re.search(r'HK1:1$', t)
                    or re.match(r'M\d+:COM\d+$', t)
                    and re.search(r'common contact for (.*[Ff]an\b|.*[Mm]agnet|.*cooling)', r_['use'])
                )
                if hot:
                    for o in ('K1', 'K2'):
                        if live[o][net.top(t)]:
                            say(
                                f"rail {m}: {r_['use'] if 'common' in r_['use'] else 'heater ' + t} has power although {o} is open"
                            )
                    if not live[None][net.top(t)]:
                        say(f'rail {m}: nothing feeds {t}')
        load = C.Counter()
        for q in L['feeds']:
            load[q['starts_at']] += num(q['load_A'])
        for c in L['circuits']:
            x, w = c['circuit'], re.match(r'(24|48) V (\d+)', c['supply'])
            if w and c['cabinet'] == 'power':
                if not load[x]:
                    say(f'{x} feeds nothing')
                if load[x] * OVER * num(w[1]) > num(w[2]):
                    say(
                        f'{x}: {load[x] * num(w[1]):.0f} W hang on it, and {OVER:.0%} of that is more than its {w[2]} W'
                    )
    return bad


def plants():
    """[(what, change of the tables, a word that the message has to have)]"""

    def wires(f, change, k='Electrical'):
        def g(T):
            hit = [w for w in T['lists'][k]['wires'] if f(w)]
            assert hit
            for w in hit:
                change(w)

        return g

    def clamp(m, a, b, only=None):
        def g(T):
            hit = [
                r
                for r in T['rails'][m][0]
                if r['device'] == 'on the rail'
                and r['device_terminal'] == a
                and (only is None or re.search(only, r['rail_terminal']))
            ]
            assert hit
            for r in hit:
                r['device_terminal'] = b

        return g

    def order(a, b):
        def g(T):
            r = next(r for r in T['order'] if r['part_number'] == a)
            r['part_number'] = b

        return g

    to = lambda d, t: lambda w: (w['to_device'], w['to_terminal']) == (d, t)
    heat = lambda T: next(
        w for w in T['lists']['Electrical']['wires'] if w['to_device'] == 'FB:P-H1' and w['to_terminal'] == '1'
    )
    return [
        (
            'F203: the controller of the oven for 230 V on 24 V',
            lambda T: (clamp('N09', 'P-C1:L', '24L+')(T), clamp('N09', 'P-C1:N', '0V')(T)),
            '24 V',
        ),
        ('F203: the type for 230 V in H-Polymer, which has 24 V', order('TK4S-T2RN', 'TK4S-T4RN'), 'gets 24 V'),
        ('the type for 24 V in the oven, which has 230 V', order('TK4S-T4RN', 'TK4S-T2RN'), 'gets 230 V'),
        (
            'the heater of the oven fed from the side that stays on',
            lambda T: heat(T).update(from_device='FB:P-L1', from_terminal='1'),
            'has power although',
        ),
        (
            'the same in the first line',
            wires(
                lambda w: w['to_device'] == 'FB:P-H1' and w['to_terminal'] == '1',
                lambda w: w.update(from_device='FB:P-L1', from_terminal='1'),
                LISTS[1],
            ),
            'has power although',
        ),
        (
            'the heater of the oven on the supply of the electronics',
            wires(to('rail N09', 'X48:+'), lambda w: w.update(from_device='F2', from_terminal='6')),
            'has power although',
        ),
        (
            'the small heater of H-Polymer on the plus of the electronics',
            clamp('H-Polymer', '24S+', '24L+', 'HK1:1'),
            'has power although',
        ),
        (
            'the fan of the oven on the circuit of the controller',
            clamp('N09', 'P-O1:L', 'P-C1:L'),
            'has power although',
        ),
        ('a cooling fan on the plus of the electronics', clamp('N09', '24S+', '24L+', 'COM'), 'has power although'),
        (
            'the controller of the oven goes dark in a stop',
            wires(to('FB:P-C1', '1'), lambda w: w.update(from_device='FB:P-S1', from_terminal='1')),
            'goes dark',
        ),
        ('its zero from the circuit of the fan', clamp('N09', 'P-C1:N', 'X:N'), 'two circuits'),
        (
            'modules on the plus that a stop takes away',
            wires(to('rail H-Polymer', 'X1:1'), lambda w: w.update(from_device='F9', from_terminal='4')),
            'goes dark',
        ),
        (
            '48 V at the clamp of the 24 V',
            wires(to('rail H-Polymer', 'X1:1'), lambda w: w.update(from_device='G:P-H1', from_terminal='+V')),
            'gets 48 V',
        ),
        (
            'both plus joined on a rail',
            lambda T: T['rails']['N09'][0].append(
                dict(T['rails']['N09'][0][-1], device='on the rail', device_terminal='24L+', rail_terminal='X48:+')
            ),
            'meet',
        ),
        (
            'a supply without a load',
            lambda T: [
                q.update(starts_at='P-L1') for q in T['lists']['Electrical']['feeds'] if q['starts_at'] == 'P-L2'
            ],
            'feeds nothing',
        ),
        (
            'and all of it on the one beside it',
            lambda T: [
                q.update(starts_at='P-L1') for q in T['lists']['Electrical']['feeds'] if q['starts_at'] == 'P-L2'
            ],
            'more than its',
        ),
        (
            'a supply of 48 V in place of one of 24 V',
            lambda T: [
                c.update(supply='48 V 480 W') for c in T['lists']['Electrical']['circuits'] if c['circuit'] == 'P-L2'
            ],
            'gets 48 V',
        ),
    ]


def main():
    T = load()
    bad = check(T)
    if '--test' in sys.argv:
        seen, P = 0, plants()
        for name, change, word in P:
            X = copy.deepcopy(T)
            change(X)
            new = [b for b in check(X) if b not in bad and word in b]
            seen += bool(new)
            print(f'{name}:', new[0] if new else 'NOT NOTICED')
        print(f'{seen} of {len(P)} planted mistakes noticed')
        return seen < len(P)
    for b in bad:
        print(b)
    print(
        f"{len(T['rails'])} rails, {sum(len(L['wires']) for L in T['lists'].values())} wires in the cabinets of both lists, mistakes {len(bad)}"
    )
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
