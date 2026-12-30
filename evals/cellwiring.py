"""Checks the electric design of the cells from its tables alone, without the code that wrote them. Cells that share a cabinet are checked together.

python evals/cellwiring.py         one line for each mistake, exit code 1 if there is one
python evals/cellwiring.py --test  plants mistakes and fails if one of them is not noticed

It asks: Has every wire two ends that exist? Is every device connected, with plus and zero? Has every channel its wire? Does each fuse protect its wire? Do voltage drop, leakage, phases and heat stay under their limits?
Does everything sit in a cabinet, side by side and with a terminal for each wire? Is there a way for the mains around a contactor? Does a hanging axis have a drive that may carry it? Has every opening of the laser box a switch, and every cable that goes into the box a hole of its own?
What it cannot see: a wrong name of a terminal at a part whose leaflet nobody has read, and a length that the real way of a cable does not have.
"""

import ast
import collections as C
import copy
import csv
import math
import pathlib
import re
import sys

D = pathlib.Path(__file__).resolve().parents[1] / 'design'
rd = lambda p: list(csv.DictReader(open(D / p, encoding='utf-8-sig', newline='')))
CELLS = ('Motors', 'Mill', 'Lathe', 'Gauge')
SHARED = 'Electrical/Cells'
AXIS, LONG = 'Electrical/AxisCabinet', 'Electrical/LongMillCabinet'
SETS = {SHARED: CELLS, AXIS: ('Lift', 'Axis'), LONG: ('LongMill',)}  # folder of what a set of cells shares
PORT = {
    'Motors': ('PC4', 1),
    'Mill': ('PC4', 2),
    'Lathe': ('PC4', 3),
    'Gauge': ('PC4', 4),
    'Lift': ('PC5', 1),
    'Axis': ('PC5', 2),
    'LongMill': ('axis cabinet PC5', 3),  # a guest: the computer stands in the cabinet of another set
}  # computer of a cell and its network port
NUMBER = {
    'Motors': 1,
    'Mill': 2,
    'Lathe': 3,
    'Gauge': 4,
    'Lift': 6,
    'Axis': 7,
    'LongMill': 8,
}  # it stands in the names of the contactors
tree = ast.parse((D / 'src/electrical.py').read_text(encoding='utf-8'))
AMP = {0.14: 1, 0.22: 1.5} | next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'AMP' for t in n.targets))  # fmt: skip
RHO = 0.0195  # ohm mm2/m, copper at 50 C
DROP = {230: 2.5, 48: 4.0, 24: 4.0, 12: 5.0}
WAGO = 2  # wires in one terminal
FILTER_A = 36
RCD_MA, RCD_SHARE = 30, 0.35  # a residual current device may trip from half of its value on
COPPER_W = 15
D4_PLUG = 0.5  # mm2, the thickest wire for the contacts of our own drive: Molex 43030-0001
num = lambda x: float(x) if x not in ('', None, 'cable') else 0.0
STATES = {
    'Cell may run',
    'Power is on',
    'Laser has mains',
    'Heaters are cut',
}  # contacts of other devices, no device of their own
BAR = re.compile(r'^(X24[ABK]|X0C|XP|PE|PEC|power .*)$')
INSIDE = re.compile(
    r'^(K\d\d|A\d\d|FB\d\d|R\d|F\d|G0|XP|XA|X0C?|X1C?|X24[ABK]|X\w+|PEC?|PC4|A20|SW|Q\d|KB|cell frame.*|power .*|mains plug|cells cabinet A20|axis cabinet (PC5|A20)|('
    + '|'.join(NUMBER)
    + r') U\d)$'
)  # the network goes on to the drive of the next cell


def load(SHARED=SHARED):
    CELLS = SETS[SHARED]
    T = dict(cells=CELLS, shared=SHARED)
    for c in (*CELLS, SHARED):
        base = c if c == SHARED else f'{c}/electrical'
        T[c] = {k: rd(f'{base}/{k}.csv') for k in ('devices', 'wires', 'circuits', 'fuses', 'layout', 'contacts')}
        for k in ('channels', 'terminals') if c != SHARED else ('heat',):
            T[c][k] = rd(f'{base}/{k}.csv')
    T['line'] = rd('Electrical/circuits.csv')
    T['codes'] = rd('inputs/cell_codes.csv')
    T['guard'] = rd('Frame/guard.csv')
    T['line locks'] = rd('Electrical/Safety/contacts.csv')
    T['hatches'] = {c: [p['name'] for p in rd(f'{c}/data/parts.csv') if re.search(r'((^|[a-z] )[Hh]atch|lift door)( \d+)?$|^Door \d$', p['name'])] for c in CELLS}  # fmt: skip
    T['axes'] = {c: {a['axis']: a for a in rd(f'{c}/data/axes.csv')} for c in CELLS}
    T['parts'] = {c: {p['name'] for p in rd(f'{c}/data/parts.csv')} for c in CELLS}
    T['paid'] = {c: {p['name']: num(p['usd']) for p in rd(f'{c}/data/parts.csv')} for c in CELLS}
    S = {r['key']: r['value'] for r in rd('inputs/cell_electric.csv')}
    T['cabinet'] = T[SHARED]['devices'][0]['name']
    T['plug'] = 0.0
    if 'Motors' not in CELLS:  # a plug of its own, and no laser box
        T['plug'] = float(S['plug_A'])
        return T
    T['Motors']['cables'] = rd('Motors/electrical/cables.csv')
    T['gland'] = rd('Motors/electrical/gland.csv')
    T['shapes'] = rd('Motors/data/shapes.csv')
    T['hose'], T['building'] = float(S['gland_hose_mm']), float(S['building_A'])
    return T


WALLS = ('West wall', 'East wall', 'Back wall', 'Front wall', 'Feed side wall', 'Press side wall', 'Door frame', 'Roof')


def boxes(rows):
    out = {}
    for r in rows:
        if r['what'] == 'add':
            lo, hi = out.setdefault(r['name'], ([9e9] * 3, [-9e9] * 3))
            for i, k in enumerate('xyz'):
                lo[i], hi[i] = min(lo[i], num(r[k + '0'])), max(hi[i], num(r[k + '1']))
    return out


def flat(rows):
    """The walls of the laser box as flat sheets: the first shape of each, without its folded edges."""
    out = {}
    for r in rows:
        if r['what'] == 'add' and r['name'] in WALLS:
            out.setdefault(r['name'], tuple([num(r[k + e]) for k in 'xyz'] for e in '01'))
    return out


def round_cable(r):
    """Outside in mm, as in verify/src/models/laserbox.rs. A cable with plugs counts as USB, 5 mm."""
    if r['mm2'] == 'cable':
        return 5.0
    core = math.sqrt(4 * num(r['mm2']) / math.pi) * 1.13 + 0.9
    n = num(r['cores'])
    return core if n < 2 else core * 1.2 * math.sqrt(n) + 1.4 + 0.6 * bool(r['screen'])


def gland(T, say):
    """Which cables go into the laser box, taken from the places of their devices, and whether each has a hole."""
    B = boxes(T['shapes']) | flat(T['shapes'])
    dev = {d['name']: d for d in T['Motors']['devices']}

    def inside(name):
        d = dev.get(name, {})
        b = next((B[n] for n in (d.get('part'), d.get('near'), name) if n in B), None)
        if not b:
            return False
        x, y, z = ((p + q) / 2 for p, q in zip(*b))
        deep = B['Front wall'][0][1] if x < B['Feed side wall'][1][0] else B['Door frame'][0][1]
        wide = B['East wall'][0][0] if y < B['Front wall'][0][1] else B['Press side wall'][0][0]
        return B['West wall'][1][0] < x < wide and B['Back wall'][1][1] < y < deep and 900 < z < B['Roof'][0][2]

    holes = {}
    for r in T['shapes']:
        if r['what'] == 'cut' and r['name'].startswith('Cable gland'):
            holes[num(r['y0']), num(r['z0'])] = 2 * num(r['r'])
    has = {r['cable']: r for r in T['gland']}
    need = {r['cable']: round_cable(r) for r in T['Motors']['cables'] if inside(r['from']) or inside(r['to'])}
    need |= {k: T['hose'] for k in has if 'hose' in k} or {'air hose': T['hose']}
    taken = set()
    for k, d in need.items():
        h = (num(has[k]['y']), num(has[k]['z'])) if k in has and has[k]['y'] else None
        if h not in holes:
            say('Motors', f'{k} has no hole into the laser box')
        elif holes[h] < d - 0.05:
            say('Motors', f'{k} of {d:.1f} mm does not fit its hole of {holes[h]:.1f} mm')
        elif h in taken:
            say('Motors', f'{k} shares its hole into the laser box')
        taken.add(h)
    for h in holes:
        if h not in taken:
            say('Motors', f'the hole at z {h[1]:.0f} in the cable gland is empty and lets light out')


class Joined:
    def __init__(s, pairs=()):
        s.up = {}
        for a, b in pairs:
            s.join(a, b)

    def top(s, p):
        q = p
        while s.up.get(q, q) != q:
            q = s.up[q]
        while s.up.get(p, p) != q:  # the next question goes straight there
            s.up[p], p = q, s.up.get(p, p)
        return q

    def join(s, a, b):
        a, b = s.top(a), s.top(b)
        if a != b:
            s.up[a] = b


def ends(w):
    """Both ends of a wire. All clamps of a bar and both clamps of a comb are one point, a fuse with its bar is not."""
    out = []
    for e in ('from', 'to'):
        d, t = w[e + '_device'], w[e + '_terminal']
        if BAR.match(d) and d != 'XP':
            t = 'bar'
        elif re.fullmatch(r'X(?!A$|1C?$|P$)\w+', d):  # and not the motor or the scale of the axis X
            t = 'bar'
        elif re.match(r'F\d$', d) and t.startswith('zero'):
            t = 'zero'
        out.append((d, t))
    return out


def check(T):
    bad, CELLS, SHARED = [], T['cells'], T['shared']
    say = lambda c, x: bad.append(f'{c}: {x}')
    shared = {d['name'] for d in T[SHARED]['devices']}
    allw = [(c, w) for c in (*CELLS, SHARED) for w in T[c]['wires']]
    placed = {i['device'] for c in (*CELLS, SHARED) for i in T[c]['layout']}
    for c in CELLS:  # what stands at its machine is no terminal that somebody buys and mounts
        far = {d['name'] for d in T[c]['devices']}
        for k, L in (('terminals', [r['strip'] for r in T[c]['terminals']]), ('layout', [r['device'].rsplit(':', 1)[0].removeprefix(f'{c} ') for r in T[c]['layout'] if r['kind'] in ('terminal', 'fuse terminal')])):  # fmt: skip
            for n in sorted(far & set(L)):
                say(c, f'{n} stands in {k}.csv as a row of terminals, and it is no terminal')
    for c in CELLS:  # the parts list of a cell and the buying list of the cabinets go on one order
        for d in T[c]['devices']:
            if d['added'] == 'yes' and num(d['usd'] or 0) > 0 and T['paid'][c].get(d['part'], 0) > 0:
                say(c, f'{d["name"]} is paid in parts.csv and in buying.csv')
    for c in (*CELLS, SHARED):
        own = {d['name'] for d in T[c]['devices']} | {f['block'] for f in T[c]['fuses']} | T['parts'].get(c, set())
        if c == SHARED:
            own |= {f'{x} Stop button{k}' for x in CELLS for k in ('', ' 2')} | {f'{T["cabinet"]} {x}' for x in ('door', 'mounting plate', 'housing')}  # fmt: skip
        seen = set()
        for i, w in enumerate(T[c]['wires'], 1):
            n = w['wire']
            if n in seen or int(n) != i:
                say(c, f'wire {n} is numbered twice or out of order')
            seen.add(n)
            for e in ('from', 'to'):
                d, t = w[e + '_device'], w[e + '_terminal']
                if not d or not t:
                    say(c, f'wire {n} has an end without a name')
                elif d not in own | shared and not INSIDE.match(d):
                    say(c, f'wire {n} ends at {d}, which nobody knows')
            if (w['from_device'], w['from_terminal']) == (w['to_device'], w['to_terminal']):
                say(c, f'wire {n} begins and ends at the same terminal')
            if not num(w['length_m']) > 0:
                say(c, f'wire {n} has no length')
            if w['mm2'] != 'cable' and num(w['mm2']) not in AMP:
                say(c, f'wire {n} has no usual cross-section')
            a, q, v = num(w['amps']), num(w['mm2']), num(w['volts'])
            if q and a:
                if a > AMP[q]:
                    say(c, f'wire {n} carries {a} A on {q} mm2')
                drop = 200 * num(w['length_m']) * RHO * a / q / v
                if v in DROP and drop > DROP[v]:
                    say(c, f'wire {n} loses {drop:.1f} % of {v:.0f} V')

    # every device has its wires
    for c in CELLS:
        at = C.defaultdict(set)
        for _, w in [(c, w) for w in T[c]['wires']] + [x for x in allw if x[0] == SHARED]:
            for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
                at[d.removeprefix(c + ' ') if d.startswith(f'{c} Stop button') else d].add(t)
        net = Joined([ends(w) for w in T[c]['wires']])
        back = {net.top((w[e + '_device'], w[e + '_terminal'])) for w in T[c]['wires'] for e in ('from', 'to') if re.fullmatch(r'M\d+', w[e + '_device']) or re.fullmatch(r'MOTOR \d brake -', w[e + '_terminal'])}  # fmt: skip
        zero = back | {
            net.top(e) for w in T[c]['wires'] for e in ends(w) if e[0] in ('X0', 'X0C') or e[1] in ('-V', 'zero')
        }
        for d in T[c]['devices']:
            n = d['name']
            if n in STATES or not d['volts'] and d['kind'] == 'other':
                continue
            if d['signal'].startswith('reading head') or d['kind'] == 'encoder' and not num(d['watts']):
                continue  # no cable of its own
            least = 1 if d['item'] in ('USB', 'usb') or d['kind'] == 'camera' or d['item'] == 'BUS' else 2
            if d['item'] == 'USB':
                continue  # the ports of the computer
            if len(at[n]) < least:
                say(c, f'{n} has {len(at[n])} connected terminals')
            elif d['volts'] == '24' and num(d['watts']) >= 1 and d['kind'] in ('valve', 'lamp', 'fan', 'pump', 'motor', 'brake', 'module'):  # fmt: skip
                if n + ' drive' in at or d['item'] == 'BUS':
                    continue
                if not any(net.top((n, t if n != 'X' else 'bar')) in zero for t in at[n]):
                    say(c, f'{n} has no way back to zero')
        for r in T[c]['channels']:
            m, k = r['module'], r['channel']
            if r['type'] in ('USB', 'CAN', 'BUS'):
                continue
            if not any(t == k or re.match(rf'{k}(\D|$)', t) for t in at[m]):
                say(c, f'channel {m}.{k} for {r["device"]} has no wire')
        for d in T[c]['devices']:  # F140, F173
            if d['kind'] == 'motor' and T['axes'][c].get(d['axis'], {}).get('brake') == 'yes':
                if 'D4' in d['driven_by']:
                    say(c, f'{d["name"]} can fall and hangs on our own drive')
                if f'{d["name"]} brake' not in at:
                    say(c, f'the brake of {d["name"]} has no wire')

        # F161: every motor of 48 V hangs behind the contactors, the one that is only plugged in as well
        off = {d['name'] for d in T[c]['devices'] if d['kind'] == 'supply' and 'goes off in a stop' in d['signal']}
        blocks = {w['to_device'] for w in T[c]['wires'] if w['from_device'] in off and w['from_terminal'] == '+V' and w['to_terminal'] == 'bar'}  # fmt: skip
        for d in T[c]['devices']:
            if d['kind'] == 'drive' and re.fullmatch(r'U\d+', d['name']) and d['volts'] == '48':
                feed = {w['from_device'] for w in T[c]['wires'] if w['to_device'] == d['name'] and w['to_terminal'] in ('SUPPLY 3', 'SUPPLY 6', 'VDC', 'DC+')}  # fmt: skip
                if not feed or not feed <= blocks | off:
                    say(c, f'{d["name"]} has 48 V that no contactor cuts')
        # the brakes go the same way back: a brake that keeps its 24 V in a stop holds nothing. The one in a tray hangs on its drive and not on the relay board
        low = Joined([ends(w) for w in T[c]['wires'] if num(w['volts']) == 24])
        dead = {low.top(e) for w in T[c]['wires'] for e in ends(w) if e[0] in off and e[1] == '+V'}
        for d in T[c]['devices']:
            if d['kind'] != 'brake' or 'spring' not in d['safe_state']:
                continue
            at, ways = low.top((d['name'], '+')), set()
            for w in T[c]['wires']:
                for e in ends(w):
                    if low.top(e) == at and re.fullmatch(
                        r'U\d+|KB', e[0]
                    ):  # who switches the brake, and the terminal on which its 24 V comes in
                        ways.add((e[0], '24V' if e[0] == 'KB' else 'SUPPLY 2'))
            fuses = {(e[0], 'bar') for w in T[c]['wires'] for e in ends(w) for x in ways if re.fullmatch(r'F\d', e[0]) and low.top(e) == low.top(x)}  # fmt: skip
            if not ways or not fuses or any(low.top(x) not in dead for x in fuses):
                say(c, f'{d["name"]} has 24 V that no contactor cuts')
        # a motor of which one winding is turned round runs the wrong way: both ends of its cores carry the same letters
        for w in T[c]['wires']:
            (d, a), (e, b) = ends(w)
            if re.fullmatch(r'[AB][+-]', b) and a[-2:] != b and re.match(r'MOTOR \d ', a):
                say(c, f'{a} of {d} ends at {b} of {e}')
        for d in T[c]['devices']:
            if d['kind'] == 'motor' and d['volts'] == '48' and not re.match(r'U\d+[. ]', d['driven_by']):
                say(c, f'{d["name"]} hangs on no drive of the cell')
        # one plus for each net: a supply, a converter or a fuse. A second one would feed back, and a stop would not cut it
        plus = C.defaultdict(set)
        for w in T[c]['wires']:
            for d, t in ends(w):
                if t in ('+V', 'out +') or re.fullmatch(r'F\d', d) and t.isdigit():
                    plus[net.top((d, t))].add(f'{d} {t}')
        for v in plus.values():
            if len(v) > 1:
                say(c, f'{" and ".join(sorted(v))} feed the same wires')
        volts = {d['name']: d['volts'] for d in T[c]['devices']}
        for net_, v in plus.items():
            a = min(v)
            gives = {'F1': '24', 'F2': '24', 'F3': '48', '12': '12', '5 ': '5'}.get(a[:2])
            for n in volts:
                if gives and volts[n] in ('5', '12', '24') and net.top((n, '+')) == net_ and volts[n] != gives:
                    say(c, f'{n} takes {volts[n]} V and hangs on {a} with {gives} V')

    # fuses and breakers against the wires behind them
    for c in (*CELLS, SHARED):
        W = [w for w in T[c]['wires'] if w['mm2'] != 'cable']
        for f in T[c]['fuses']:
            live = (230,) if '230 V' in f.get('for', '') or f['block'] == 'F4' else (24, 48, 12)
            net = Joined([ends(w) for w in W if num(w['volts']) in live])
            a = num(f['amps'])
            p = (f['block'], f['fuse'].split(':')[1]) if ':' in f['fuse'] else (f['fuse'], '2')
            if num(f['load_A']) > a:
                say(c, f'fuse {f["fuse"]} is smaller than its load')
            hit = [w for w in W if num(w['volts']) in live[:2] and any(net.top(e) == net.top(p) for e in ends(w))]
            if not hit:
                say(c, f'fuse {f["fuse"]} feeds nothing')
            for w in hit:
                if AMP[num(w['mm2'])] < a:
                    say(c, f'fuse {f["fuse"]} of {a} A does not protect wire {w["wire"]} of {w["mm2"]} mm2')
    C_ = [r for c in CELLS for r in T[c]['circuits']] + [r for r in T[SHARED]['circuits'] if r['circuit'] == 'FB00']
    for r in C_:
        size = float(r['breaker'][1:])
        if num(r['full_A']) > size:
            say(r['cell'], f'{r["circuit"]} has a breaker smaller than its load')
        if AMP[num(r['cable_mm2'])] < size:
            say(r['cell'], f'{r["breaker"]} of {r["circuit"]} does not protect {r["cable_mm2"]} mm2')
        for w in T.get(r['cell'], T[SHARED])['wires']:
            if (w['from_device'], w['from_terminal'][:1]) in ((r['circuit'], '2'), (r['circuit'], 'N')) and w['to_device'][:2] != 'FB' and AMP[num(w['mm2'])] < size:  # fmt: skip
                say(r['cell'], f'wire {w["wire"]} behind {r["circuit"]} is too thin')
    for c in CELLS:
        for size, rows in (
            (r['behind'], [x for x in T[c]['circuits'] if x['behind'] == r['behind']]) for r in T[c]['circuits']
        ):
            if size and sum(num(x['full_A']) for x in rows) > float(size.split(' C')[1]):
                say(c, f'{size} is smaller than the sum behind it')
        for w in T[c]['wires']:
            if w['volts'] in ('230', '230.0') and w['from_device'][0] in 'RKF' and w['use'] in ('to the residual current device', 'to everything that a stop switches off', 'both contactors in series', 'comb bar'):  # fmt: skip
                if AMP[num(w['mm2'])] < float(T[c]['circuits'][0]['behind'].split(' C')[1]):
                    say(c, f'wire {w["wire"]} is too thin for the breaker of the cell')
    leak = C.Counter()
    for r in C_:
        leak[r['residual_device']] += num(r['leakage_mA'])
    for k, v in leak.items():
        if v > RCD_MA * RCD_SHARE:
            say(SHARED, f'{k} sees {v} mA of leakage, {RCD_MA * RCD_SHARE:.1f} are planned at most')

    # phases
    ph = C.Counter()
    for r in T['line'] if not T['plug'] else ():
        ph[r['phase']] += num(r['input_A'])
    for r in C_:
        if r['phase'] not in (('L',) if T['plug'] else ('L1', 'L2', 'L3')):
            say(r['cell'], f'{r["circuit"]} has no phase')
        ph[r['phase']] += num(r['full_A'])
    for k, v in ph.items():
        most = T['plug'] or min(T['building'], FILTER_A)
        if v > most:
            say(SHARED, f'{k} carries {v:.1f} A, the building gives {most:g}')

    # ways of the mains: without one of the two contactors nothing that a stop switches off may have mains
    for c in CELLS:
        W = [w for w in T[c]['wires'] if num(w['volts']) == 230]
        off = [d['name'] for d in T[c]['devices'] if 'goes off in a stop' in d['signal'] or 'servo' in d['item']]
        groups = [(['power'], off)]
        if any(d['name'] == 'Laser source' for d in T[c]['devices']):
            groups += [(['laser'], ['Laser source', 'Laser lamp']), (['heat'], [d['name'] for d in T[c]['devices'] if 'heaters, goes off' in d['signal']])]  # fmt: skip
        no = NUMBER[c]
        poles = {
            'power': [f'K{no}1', f'K{no}2'],
            'laser': [f'K{no}3', f'K{no}4'],
            'heat': ['Heater contactor 1', 'Heater contactor 2'],
        }
        for (kind,), devices in groups:
            for out in (None, *poles[kind]):
                net = Joined([ends(w) for w in W])
                for w in W:
                    for d, t in ends(w):
                        for x, y in (('1/L1', '2/T1'), ('3/L2', '4/T2'), ('1', '2'), ('3', '4'), ('N', "N'")):
                            if d != out and re.match(r'(K\d\d|FB|R\d|Heater contactor|Laser isolator)', d):
                                net.join((d, x), (d, y))
                live = {net.top(e) for w in W for e in ends(w) if e[0] == 'XP'}
                for d in devices:
                    got = [t for w in W for e, t in ends(w) if e == d and net.top((e, t)) in live]
                    if out and got:
                        say(c, f'{d} has mains although {out} is open')
                    if not out and len(set(got)) < 2:
                        say(c, f'{d} never gets both poles of the mains')

    # cables of the solenoids hold nothing else
    for c in CELLS:
        use = C.defaultdict(set)
        for w in T[c]['wires']:
            if w['cable'].startswith('WY'):
                use[w['cable']].add(w['use'].split(',')[0].split(':')[0])
        for d in T[c]['devices']:
            if d['kind'] == 'lock' and 'guard locking' in d['note'] and f'WY {d["name"]}' not in use:
                say(c, f'the solenoid of {d["name"]} has no cable of its own')
        for k, u in use.items():
            if any('solenoid' not in x for x in u):
                say(c, f'cable {k} holds more than the current of a solenoid')

    # ways to the danger: every door of the guard has a lock, every hatch of a cell a lock or a board of springs, and all of them stand in the contacts
    locks = {r['device'] for r in T['line locks'] if re.fullmatch(r'B\d', r['device'])}
    doors = [r for r in T['guard'] if r['kind'] == 'door']
    if len(locks) != len(doors) and not T['plug']:
        say('line', f'the guard has {len(doors)} doors and the safety circuit {len(locks)} locks')
    for c in CELLS:
        watched = {r['device'] for r in T[c]['contacts']}
        for h in T['hatches'][c]:
            no = re.search(r'( \d+)?$', h)[0]
            if not {f'{h} lock', f'Contact board{no}'} & watched:
                say(c, f'nothing watches {h}')

    # the laser box: whatever opens has a switch, and no cable goes through a wall without a hole
    if 'Motors' in CELLS:
        for way, name in (('Door leaf', 'Door leaf switch'), ('Roof', 'Laser cover switch'), ('Scrap drawer', 'Scrap drawer switch')):  # fmt: skip
            if way in T['parts']['Motors'] and sum(r['device'] == name for r in T['Motors']['contacts']) < 2:
                say('Motors', f'{way} opens the laser box and has no switch with two contacts')
        gland(T, say)

    # boards of the hatches
    codes = T['codes'] if 'Gauge' in CELLS else []
    pairs = [tuple(sorted((int(r['spring_a']), int(r['spring_b'])))) for r in codes]
    if len(set(pairs)) < len(pairs):
        say('Gauge', 'two hatches have a pair of springs in common')
    by = C.defaultdict(list)
    for r, p in zip(codes, pairs):
        by[r['hatch']] += p
        if p[1] - p[0] < 2:
            say('Gauge', f'hatch {r["hatch"]}: springs {p} are neighbours, a chip could join them')
    for h, p in by.items():
        if len(set(p)) != 4 or not set(p) <= set(range(1, 7)):
            say('Gauge', f'hatch {h}: its two channels share a spring')
    if 'Gauge' in CELLS and len(by) != sum(
        bool(re.fullmatch(r'Contact board( \d+)?', d['name'])) for d in T['Gauge']['devices']
    ):
        say('Gauge', 'inputs/cell_codes.csv has another number of hatches than the drawings')

    # places
    room = C.defaultdict(dict)
    for c in (*CELLS, SHARED):
        for i in T[c]['layout']:
            room[i['cabinet']][i['device']] = tuple(num(i[k]) for k in ('x', 'y', 'width', 'height'))
    plates = {T['cabinet']: (750, 1150)}
    for cab, items in room.items():
        L = sorted(items.items(), key=lambda t: t[1][0])
        for a, (n, (x, y, w, h)) in enumerate(L):
            if x < 0 or y < 0 or cab in plates and (x + w > plates[cab][0] or y + h > plates[cab][1]):
                say(cab, f'{n} hangs over the edge of the plate')
            for m, (x2, y2, w2, h2) in L[a + 1 :]:
                if x2 >= x + w - 0.05:
                    break
                if y < y2 + h2 - 0.05 and y2 < y + h - 0.05:
                    say(cab, f'{n} and {m} stand in the same place')
    for c in CELLS:
        for t in T[c]['terminals']:
            if t['strip'].startswith(('XA', 'X0C', 'PE')):
                continue
            n = f"{t['strip']}:{t['terminal']}"
            if not {n, f'{c} {n}'} & {i['device'] for i in T[c]['layout']} and t['terminal'] not in ('bar', 'zero bar'):  # fmt: skip
                say(c, f'terminal {n} stands in no cabinet')
        use = C.Counter()
        for w in T[c]['wires']:
            for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
                if not BAR.match(d) and not w['use'].startswith('jumper') and not re.match(r'F\d$', d):
                    use[d, t] += 1
        for (d, t), k in use.items():
            if k > WAGO and not (t in ('+V', '-V', 'DC+', 'DC-')):
                say(c, f'{k} wires in terminal {d}:{t}')
    whole = Joined([ends(w) for _, w in allw])
    for d in T[SHARED]['devices']:
        n = d['name']
        if d['volts'] == '24' and num(d['watts']):
            mine = [e for _, w in allw for e in ends(w) if e[0] == n]
            if not any(whole.top(e) == whole.top(('X0C', 'bar')) for e in mine):
                say(SHARED, f'{n} has no way back to zero')
        if re.fullmatch(r'(A1\d|K\d\d|R\d|G0|G12|H4|N4|PC\d|A20)', n) and n not in placed:
            say(SHARED, f'{n} stands in no cabinet')
        if re.fullmatch(r'(A1\d|K\d\d|G0|G12|H4|N4|PC\d|A20|R\d)', n) and sum(n in (w['from_device'], w['to_device']) for _, w in allw) < 2:  # fmt: skip
            say(SHARED, f'{n} is not connected')
    bad += [f'{c}: {x}' for c, x in computer(T, allw)]
    clamps = sum(i['device'].startswith('X0C:') for i in T[SHARED]['layout'])
    ends_ = sum(e == 'X0C' for _, w in allw for e in (w['from_device'], w['to_device']))
    if ends_ > WAGO * clamps:
        say(SHARED, f'{ends_} wires want zero and there are {clamps} terminals')

    # heat: the losses of the table must cover what the devices say, and the air stays under its limit
    for h in T[SHARED]['heat']:
        inside = 30 + num(h['loss_W']) / (num(h['walls_W_K']) + num(h['air_m3_h']) * 0.34)
        if inside > num(h['limit_C']):
            say(h['cabinet'], f'{inside:.0f} C inside')
    drives = {c: sum(num(d['watts']) for d in T[c]['devices'] if d['kind'] == 'drive' and d['added']) for c in CELLS}
    if sum(num(h['loss_W']) for h in T[SHARED]['heat']) < sum(drives.values()) + COPPER_W:
        say(SHARED, 'the table of heat has less than the drives alone')
    return bad


def computer(T, allw):
    """Plugs of the computer and of our own drives. The program runs one line of drives for each cell, on a network card of its own."""
    out, CELLS, SHARED = [], T['cells'], T['shared']
    links = {(w['from_device'], w['from_terminal']): (c, w['to_device']) for c, w in allw if w['mm2'] == 'cable'}
    ports = [w for _, w in allw if re.search(r'PC\d$', w['from_device']) and w['from_terminal'].startswith('LAN')]
    for c in CELLS:
        pc, n = PORT[c]
        chain = {d['name'] for d in T[c]['devices'] if d['kind'] == 'drive' and re.fullmatch(r'U\d+', d['name']) and 'ODrive' not in d['item']}  # fmt: skip
        hop = {w['from_device']: w['to_device'] for w in T[c]['wires'] if w['use'].startswith('EtherCAT')}
        at, seen = links.get((pc, f'LAN {n}'), ('', ''))[1], []
        while at and at not in seen:
            seen.append(at)
            at = hop.get(at)
        if set(seen) != chain:
            out.append((c, f'its network port {n} reaches {len(seen)} of its {len(chain)} drives'))
    if len(ports) != len(CELLS):
        out.append((SHARED, f'{len(ports)} lines of drives start at the computer'))
    for d in ('PC4', 'PC5', 'H4'):  # each has four sockets
        used = [w['from_terminal'] for _, w in allw if w['from_device'] == d and w['from_terminal'].startswith('USB ')]
        if any(k > 1 for k in C.Counter(used).values()) or not set(used) <= {f'USB {i}' for i in range(1, 5)}:
            out.append((SHARED, f'{d} has no socket for {sorted(used)}'))
    for d in T[SHARED]['devices']:
        for _, w in allw:
            t = w['from_terminal'] if w['from_device'] == d['name'] else w['to_terminal'] if w['to_device'] == d['name'] else ''  # fmt: skip
            if d['name'] in ('PC4', 'PC5', 'A20') and re.search(r'[+-]$', t) and num(w['volts']) != num(d['volts']):
                out.append((SHARED, f'{d["name"]} takes {d["volts"]} V and wire {w["wire"]} has {w["volts"]}'))
    for c in CELLS:
        ours = {d['name'] for d in T[c]['devices'] if d['kind'] == 'drive' and d['item'] == 'D4'}
        for w in T[c]['wires']:
            for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])):
                if d in ours and w['mm2'] != 'cable' and t != 'housing' and num(w['mm2']) > D4_PLUG:
                    out.append((c, f'wire {w["wire"]} of {w["mm2"]} mm2 does not go into the plug of {d}'))
    return out


def plants():
    """[(what, change of the tables)]"""

    def wire(c, **k):
        """First wire with these ends."""
        return lambda T: next(w for w in T[c]['wires'] if all(re.fullmatch(v, w[x]) for x, v in k.items()))

    def put(find, **k):
        return lambda T: find(T).update(k)

    def lose(c, test):
        def f(T):
            keep = [w for w in T[c]['wires'] if not test(w)]
            assert len(keep) < len(T[c]['wires'])
            for i, w in enumerate(keep, 1):
                w['wire'] = str(i)
            T[c]['wires'] = keep

        return f

    def row(c, table, key, value, **k):
        return lambda T: next(r for r in T[c][table] if r[key] == value).update(k)

    def bypass(T):
        w = dict(next(w for w in T['Mill']['wires'] if w['to_device'] == 'K22' and w['to_terminal'] == '1/L1'))
        T['Mill']['wires'].append(dict(w, wire=str(len(T['Mill']['wires']) + 1), to_terminal='2/T1'))

    def hang(T):
        d = next(
            d
            for d in T['Gauge']['devices']
            if d['kind'] == 'motor' and T['axes']['Gauge'].get(d['axis'], {}).get('brake') == 'yes'
        )
        d['driven_by'] = d['driven_by'].replace('CL57E-4A', 'D4')

    def move(T):
        a, b = T[SHARED]['layout'][3:5]
        b.update(cabinet=a['cabinet'], x=a['x'], y=a['y'])

    def one_phase(T):
        for c in CELLS:
            for r in T[c]['circuits']:
                r['phase'] = 'L1'

    return [
        ('an end without a name', put(wire('Mill', to_device='XA'), to_terminal='')),
        ('a wire to a device that does not exist', put(wire('Lathe', to_device='X0C?'), to_device='B77')),
        ('a sensor without wires', lose('Motors', lambda w: 'Wire sensor' in (w['from_device'], w['to_device']))),
        ('24 V on the 12 V of a small actuator', put(wire('Motors', to_device='Stacker lift', from_device='X12', to_terminal=r'\+'), from_device='F1', from_terminal='3')),  # fmt: skip
        ('a valve without zero', lose('Mill', lambda w: w['from_device'] == 'Air vent' and w['from_terminal'] == '-')),
        ('a channel without a wire', lose('Gauge', lambda w: re.fullmatch(r'M\d', w['to_device']) and w['to_terminal'] == '1')),  # fmt: skip
        ('a thin wire behind a large fuse', put(wire('Motors', use='48 V of U1', from_device='F3'), mm2='0.5')),
        ('a thin wire behind a breaker', put(wire('Mill', from_device='FB21', from_terminal='2'), mm2='0.75')),
        ('a cable that is ten times as long', put(wire('Lathe', use='48 V of U3.*'), length_m='60')),
        ('a fuse smaller than its load', row('Motors', 'fuses', 'fuse', 'F1:2', amps='0.1')),
        ('a fuse of 230 V too big for its wire', row('Motors', 'fuses', 'fuse', 'F4:1', amps='16.0')),
        ('too much leakage behind one residual device', row('Motors', 'circuits', 'circuit', 'FB12', leakage_mA='9')),
        ('all cells on one phase', one_phase),
        ('a breaker smaller than its load', row('Motors', 'circuits', 'circuit', 'FB50', breaker='C10')),
        ('mains around a contactor', bypass),
        ('the laser on the wrong side of its contactors', put(wire('Motors', to_device='Laser isolator', to_terminal='1'), from_device='K13', from_terminal='1/L1')),  # fmt: skip
        ('heater supply not behind its second contactor', put(wire('Motors', from_device='Heater contactor 2', from_terminal='2/T1'), from_device='Heater contactor 1')),  # fmt: skip
        ('a hanging axis on our own drive', hang),
        ('a brake without its wires', lose('Gauge', lambda w: w['from_device'].endswith(' brake') or w['to_device'].endswith(' brake'))),  # fmt: skip
        ('two devices in one place', move),
        ('a terminal in no cabinet', lambda T: T['Motors'].update(layout=[i for i in T['Motors']['layout'] if i['device'] != 'X0:3'])),  # fmt: skip
        ('three wires in one terminal', put(wire('Lathe', to_device='X1C?', to_terminal='2|3'), to_terminal='1')),
        ('two springs of one channel side by side', lambda T: T['codes'][0].update(spring_b='2')),
        ('the same board at two hatches', lambda T: T['codes'][2].update(spring_a='1', spring_b='3')),
        ('a solenoid in the cable of the contacts', put(wire('Mill', to_terminal='E1'), cable='WB Pallet hatch lock')),
        ('a fourth door in the guard', lambda T: T['guard'].append(dict(T['guard'][3], side='right end'))),
        ('a new hatch that nobody watches', lambda T: T['hatches']['Mill'].append('Side hatch')),
        ('nobody watches the scrap drawer', lambda T: T['Motors'].update(contacts=[r for r in T['Motors']['contacts'] if 'drawer' not in r['device']])),  # fmt: skip
        ('a cable that is thicker than its hole', lambda T: next(r for r in T['Motors']['cables'] if r['cable'] == 'WM Cut X motor').update(mm2='2.5')),  # fmt: skip
        ('one more cable into the laser box', lambda T: T['Motors']['cables'].append(dict(next(r for r in T['Motors']['cables'] if r['cable'] == 'W Camera'), cable='W Camera 2'))),  # fmt: skip
        ('a hole of the gland that is not there', lambda T: T.update(shapes=[r for r in T['shapes'] if not (r['what'] == 'cut' and r['name'].startswith('Cable gland') and r['z0'] == T['gland'][0]['z'].removesuffix('.0'))])),  # fmt: skip
        ('a cabinet that gets too hot', lambda T: T[SHARED]['heat'][2].update(loss_W='600')),
        ('two cells on one line of drives', put(wire('Mill', from_device='PC4', from_terminal='LAN 2'), from_device='Motors U7', from_terminal='OUT')),  # fmt: skip
        ('a cell at the port of another', put(wire('Lathe', from_device='PC4', from_terminal='LAN 3'), from_terminal='LAN 1')),  # fmt: skip
        ('a drive that no network reaches', put(wire('Motors', from_device='U3', from_terminal='OUT'), to_device='U5')),
        ('24 V at the computer', put(wire(SHARED, to_device='PC4', to_terminal=r'12 V \+'), volts='24')),
        ('a fifth USB socket', put(wire(SHARED, to_device='H4', to_terminal='USB'), from_terminal='USB 5')),
        ('two devices in one USB socket', put(wire('Mill', from_device='PC4', from_terminal='USB 2'), from_terminal='USB 3')),  # fmt: skip
        ('a wire that is too thick for the plug of our drive', put(wire('Mill', to_device='U2', to_terminal='SUPPLY 5'), mm2='0.75')),  # fmt: skip
        ('a controller that is not connected', lose(SHARED, lambda w: 'A20' in (w['from_device'], w['to_device']))),
        ('a load cell that is paid in two lists', row('Motors', 'devices', 'name', 'Wire load cell', added='yes', usd='20.45')),  # fmt: skip
    ]


def strangers():
    """Cells with an electric design that this check does not know."""
    known = {c for s in SETS.values() for c in s}
    return [f'{p.parent.name}: nobody checks its wires' for p in D.glob('*/electrical') if p.parent.name not in known and (p.parent / 'data/axes.csv').exists()]  # fmt: skip


def guests(TT):
    """A set may use sockets of the cabinet of another set. Each socket must be there, and only one cable may be in it."""
    out = []
    host = {T['cabinet']: s for s, T in TT.items()}
    ends_ = lambda T: [((w[e + '_device'], w[e + '_terminal']), w) for c in (*T['cells'], T['shared']) for w in T[c]['wires'] for e in ('from', 'to')]  # fmt: skip
    for s, T in TT.items():
        for (d, t), w in ends_(T):
            name = next((n for n in host if d.startswith(n + ' ') and host[n] != s), None)
            if not name:
                continue
            home, there = d.removeprefix(name + ' '), TT[host[name]]
            if not any(x['name'] == home for x in there[there['shared']]['devices']):
                out.append(f'{T["cabinet"]}: {d} does not exist')
            taken = [q for q, _ in ends_(there) if q == (home, t)]
            others = [q for x, U in TT.items() if x != s for q, _ in ends_(U) if q == (d, t)]
            if (taken or others) and not t.startswith('8'):
                out.append(f'{T["cabinet"]}: {t} of {d} is taken')
            if t.startswith('LAN ') and t[4:] not in '1234' or t.startswith('USB ') and t[4:] not in '1234':
                out.append(f'{T["cabinet"]}: {d} has no {t}')
            if home.startswith('A20') and (not re.fullmatch(r'[1-8][AB]', t) or taken):
                out.append(f'{T["cabinet"]}: line {t} of {d} is not free')
    return out


def plants_lift():
    S = 'Electrical/AxisCabinet'

    def put(c, find, **k):
        return lambda T: next(w for w in T[c]['wires'] if all(re.fullmatch(v, w[x]) for x, v in find.items())).update(k)

    def lose(c, name):
        def f(T):
            keep = [w for w in T[c]['wires'] if name not in (w['from_device'], w['to_device'])]
            assert len(keep) < len(T[c]['wires'])
            for i, w in enumerate(keep, 1):
                w['wire'] = str(i)
            T[c]['wires'] = keep

        return f

    def bypass(T):
        w = next(w for w in T['Lift']['wires'] if w['to_device'] == 'K62' and w['to_terminal'] == '1/L1')
        T['Lift']['wires'].append(dict(w, wire=str(len(T['Lift']['wires']) + 1), to_terminal='2/T1'))

    return [
        ('the lift hangs on the computer of the four cells', put('Lift', dict(from_device='PC5'), from_device='PC4')),
        (
            'the lift is plugged in at the port of the next machine',
            put('Lift', dict(from_device='PC5'), from_terminal='LAN 2'),
        ),
        ('24 V at the second computer', put(S, dict(to_device='PC5', to_terminal=r'12 V \+'), volts='24')),
        ('the lift hangs on our own drive', lambda T: T['Lift']['devices'][0].update(driven_by='U1.1 D4')),
        ('the brake of the lift has no wires', lose('Lift', 'Axis lift motor brake')),
        ('the sensor at the nut of the lift has no wires', lose('Lift', 'Axis lift gap switch')),
        ('mains around a contactor of the lift', bypass),
        ('nobody watches the door of the lift', lambda T: T['Lift'].update(contacts=[r for r in T['Lift']['contacts'] if 'door' not in r['device']])),  # fmt: skip
        ('the solenoid of the door in the cable of its contacts', put('Lift', dict(to_terminal='E1'), cable='WB Axis lift door lock')),  # fmt: skip
        (
            'more than the plug of the cabinet gives',
            lambda T: [T[c]['circuits'][2].update(full_A='9.5') for c in ('Lift', 'Axis')],
        ),
        ('the motor under test has 48 V that a stop leaves on', put('Axis', dict(to_device='U2', to_terminal='SUPPLY 3'), from_device='G1', from_terminal='+V')),  # fmt: skip
        ('the brake in the tray has 24 V that a stop leaves on', put('Axis', dict(to_device='U2', to_terminal='SUPPLY 2'), from_device='XdrivesC', from_terminal='1.3')),  # fmt: skip
        ('the brake of the lift has 24 V that a stop leaves on', put('Lift', dict(to_device='KB', to_terminal='24V'), from_device='XdrivesC', from_terminal='1.3')),  # fmt: skip
        ('a winding of the motor in the tray turned round', put('Axis', dict(to_device='Tray motor 1', to_terminal=r'B\+'), from_terminal='MOTOR 3 B-')),  # fmt: skip
        ('the solenoid of the hatch of the axis cell in the cable of its contacts', put('Axis', dict(to_device='Hatch lock', to_terminal='E1'), cable='WB Hatch lock')),  # fmt: skip
        ('the motor under test hangs on no drive', lambda T: next(d for d in T['Axis']['devices'] if d['name'] == 'Tray motor 1').update(driven_by='')),  # fmt: skip
        ('a torque ring without its wires', lose('Axis', 'Side torque ring')),
        ('a motor in the list of terminals', lambda T: T['Axis']['terminals'].append(dict(T['Axis']['terminals'][0], strip='X motor', terminal='A+'))),  # fmt: skip
        ('a switch among the terminals of a box', lambda T: T['Axis']['layout'].append(dict(T['Axis']['layout'][1], device='X home:1', kind='terminal'))),  # fmt: skip
        ('nobody watches the hatch of the axis cell', lambda T: T['Axis'].update(contacts=[r for r in T['Axis']['contacts'] if 'Hatch' not in r['device']])),  # fmt: skip
        ('24 V on a small actuator', put('Axis', dict(to_device='Hook actuator', from_device='X12C?', to_terminal=r'\+'), from_device='F1', from_terminal='1')),  # fmt: skip
        ('the camera at a socket that is taken', put('Axis', dict(to_device='Camera'), from_terminal='USB 1')),
        ('the axis cell at the port of the lift', put('Axis', dict(from_device='PC5', from_terminal='LAN 2'), from_terminal='LAN 1')),  # fmt: skip
        (
            'the fan of the cabinet is not connected to zero',
            put(S, dict(from_device='axis cabinet fan 1'), to_device='XA'),
        ),
    ]


def plants_long():
    L = 'LongMill'

    def put(c, find, **k):
        return lambda T: next(w for w in T[c]['wires'] if all(re.fullmatch(v, w[x]) for x, v in find.items())).update(k)

    def lose(name):
        def f(T):
            keep = [w for w in T[L]['wires'] if name not in (w['from_device'], w['to_device'])]
            assert len(keep) < len(T[L]['wires'])
            for i, w in enumerate(keep, 1):
                w['wire'] = str(i)
            T[L]['wires'] = keep

        return f

    def bypass(T):
        w = next(w for w in T[L]['wires'] if w['to_device'] == 'K82' and w['to_terminal'] == '1/L1')
        T[L]['wires'].append(dict(w, wire=str(len(T[L]['wires']) + 1), to_terminal='2/T1'))

    dev = lambda name, **k: lambda T: next(d for d in T[L]['devices'] if d['name'] == name).update(k)
    return [
        ('the long mill at the port of the axis cell', put(L, dict(from_device='axis cabinet PC5', from_terminal='LAN 3'), from_terminal='LAN 2')),  # fmt: skip
        ('its CAN adapter in the socket of the camera of the axis cell', put(L, dict(from_device='axis cabinet PC5', from_terminal='USB 3'), from_terminal='USB 2')),  # fmt: skip
        ('its modules on the line of the lift', put(L, dict(from_device='axis cabinet A20', from_terminal='8A'), from_terminal='6A')),  # fmt: skip
        ('mains around a contactor of the long mill', bypass),
        ('one motor of the bridge without a drive', dev('Y motor left', driven_by='')),
        ('one home switch of the bridge without its wires', lose('Y home 2')),
        ('nobody watches the second door', lambda T: T[L].update(contacts=[r for r in T[L]['contacts'] if 'Door 2' not in r['device']])),  # fmt: skip
        ('the second stop button is not connected', lambda T: T[LONG].update(wires=[dict(w, wire=str(i)) for i, w in enumerate([w for w in T[LONG]['wires'] if 'Stop button 2' not in w['from_device'] + w['to_device']], 1)])),  # fmt: skip
        ('the spindle on 48 V that a stop leaves on', put(L, dict(to_device='U3', to_terminal=r'DC\+'), from_device='G1', from_terminal='+V')),  # fmt: skip
        ('more than the plug of the long mill gives', lambda T: T[L]['circuits'][3].update(full_A='14')),
        ('its cabinet without a fan', lambda T: T[LONG]['heat'][1].update(air_m3_h='0')),
        ('a brake of the head without its wires', lose('Z motor brake')),
    ]


def main():
    TT = {s: load(s) for s in SETS}
    BB = {s: check(T) for s, T in TT.items()}
    BB[LONG] = BB[LONG] + guests(TT)
    if '--test' in sys.argv:
        found, P = 0, [(SHARED, *p) for p in plants()] + [(AXIS, *p) for p in plants_lift()] + [
            (LONG, *p) for p in plants_long()
        ]
        for s, name, change in P:
            X = copy.deepcopy(TT[s])
            change(X)
            new = [b for b in check(X) + (guests({**TT, s: X}) if s == LONG else []) if b not in BB[s]]
            found += bool(new)
            print(f'{name}:', new[0] if new else 'NOT NOTICED')
        print(f'{found} of {len(P)} planted mistakes noticed')
        return found < len(P)
    bad = [*(b for B in BB.values() for b in B), *strangers()]
    for b in bad[:60]:
        print(b)
    for s, T in TT.items():
        W = [w for c in (*SETS[s], s) for w in T[c]['wires']]
        drop = max(num(w['drop_pct']) for w in W)
        print(f'{T["cabinet"]}: {len(W)} wires, {sum(len(T[c]["devices"]) for c in (*SETS[s], s))} devices, largest drop {drop} %, mistakes {len(BB[s])}')  # fmt: skip
    return bool(bad)


if __name__ == '__main__':
    sys.exit(main())
