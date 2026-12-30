"""The second way to the drives of the first line, and the modules that it does without. Called by first_wire.py, first_check.py and firstline.py.

leads.csv          every network lead of the cabinets with its length, its way and the number on both ends
dark.csv           what one fault takes away: which drives go dark, which are cut off although they have supply, which machines stand still
empty_modules.csv  modules that planning/swaps.csv leaves out because no program reads them, and the wires that nobody lays. Control/run.py puts them into site.json
"""

import collections as C, functools, pathlib, re, sys

import leads
from first_places import f, owner, table

CONTROL = pathlib.Path(__file__).resolve().parents[1] / 'Control'
KIND = {'4-channel load cell transmitter, RS485': 'LC3'}  # names in the swaps -> modules on the rails
MACHINE = r'[A-Z]-[A-Z][\w-]+|N\d\d'


def tables(T):
    lay = [r for r in T['layout'] if r['state'] == 'in place']
    return dict(leads=leads.table(T['connections'], lay), dark=dark(T['drives']), empty_modules=absent())


@functools.cache
def _absent():
    out = []
    for r in table('../planning/swaps.csv'):
        if r['state'] != 'planned' or r['name'] not in KIND or not r['new_part'].startswith('left out'):
            continue
        where = re.findall(MACHINE, r['why'].partition('. ')[0])
        assert len(where) == int(r['pieces']), f"swaps.csv: {r['pieces']} pieces of {r['name']}, and these places: {where}"  # fmt: skip
        for m in where:
            a = next(a for a in table('Control/address.csv') if a['machine'] == m and a['module'] == KIND[r['name']])
            W = [w for w in table(f'Machines/{m}/wires.csv') if (w['slot'], w['terminal']) == (a['slot'], a['module'])]
            out.append(dict(machine=m, rail=a['rail'], slot=a['slot'], module=a['module'], line=a['line'], address=a['address'], wires_that_nobody_lays=' '.join(w['wire'] for w in W), what='its place on the rail stays free, with the number that it gets later', why=r['step']))  # fmt: skip
    return out


def absent():
    return [dict(r) for r in _absent()]


def dark(drives):
    """One row for each breaker of the motors and each drive that passes the data on with that supply. Our own drive D4 has a second supply for its network, so it stays on the line."""
    names = sorted({r['drive'].partition('.')[0] for r in drives})
    sys.path.insert(0, str(CONTROL))
    import simring

    machines = C.defaultdict(set)
    [machines[r['drive'].partition('.')[0]].add(r['machine']) for r in drives]
    own = {r['drive'].partition('.')[0] for r in drives if r['board'] == 'D4'}
    ways = C.defaultdict(set)
    [ways[r['breaker']].add(r['drive'].partition('.')[0]) for r in drives]
    text = lambda s: ', '.join(sorted(s)) or 'none'
    stand = lambda s: {m for u in s for m in machines[u]}
    out = [dict(fault='one network lead, whichever', no_supply='none', dark='none', cut_off_with_supply='none', machines_without_motors='none', other_machines='none')]  # fmt: skip
    faults = [(f'breaker {b}', s, s - own) for b, s in sorted(ways.items())]
    faults += [(f'electronics of {u}', {u}, {u}) for u in names]
    for what, hit, off in faults:
        w = simring.Wire(len(names), True)
        w.dead = {i for i, u in enumerate(names) if u in off}
        there = set(w.exchange([60], 1.0)[0])
        cut = {u for i, u in enumerate(names) if i not in there} - off
        out.append(dict(fault=what, no_supply=text(hit), dark=text(off), cut_off_with_supply=text(cut), machines_without_motors=text(stand(hit)), other_machines=text(stand(cut) - stand(hit))))  # fmt: skip
    return out


# ---------------------------------------------------------------- the rule, with its own way to the same answers


def ring(P, X, B):
    bad, E = [], lambda k: X[f'Electrical/{k}.csv']
    names = sorted({r['drive'].partition('.')[0] for r in E('drives')})
    W = [w for w in E('connections') if w['use'] == leads.RING]
    after = {w['from_device']: w for w in W}
    if len(after) != len(W):
        bad.append('connections.csv: two network leads leave the same drive')
    at, gone = leads.PC, []
    while at in after and len(gone) <= len(names):
        at = after[at]['to_device']
        gone.append(at)
    if gone != [*names, leads.PC]:
        bad.append(f'connections.csv: the network goes over {len(gone)} places and ends at {at}. It has to pass each of the {len(names)} drives once and end at the computer')  # fmt: skip
    ends = [t for w in W for d, t in ((w['from_device'], w['from_terminal']), (w['to_device'], w['to_terminal'])) if d == leads.PC]  # fmt: skip
    if sorted(t.split()[0] for t in ends) != ['LAN1', 'LAN2']:
        bad.append(f'connections.csv: the drives hang on {ends} of the computer, and not on both ports')
    other = [w['wire'] for w in E('connections') if w['use'] != leads.RING and any(w[a].endswith('PC1') and w[b].startswith('LAN') for a, b in (('from_device', 'from_terminal'), ('to_device', 'to_terminal')))]  # fmt: skip
    bad += [f'connections.csv: wire {n} takes a port of the computer that belongs to the drives' for n in other]
    pair = lambda w: {w['from_device'], w['to_device']}
    if not any(pair(w) == {'G12', 'X12'} and '+Vo' in (w['from_terminal'], w['to_terminal']) for w in E('connections')):  # fmt: skip
        bad.append('connections.csv: the strip X12 does not get its 12 V')
    for d in ('PC1', 'PC2', 'SW1'):
        if not any(pair(w) == {d, 'X12'} and '+' in (w['from_terminal'], w['to_terminal']) for w in E('connections')):
            bad.append(f'connections.csv: {d} does not get its 12 V')
    cat = {w['wire']: w for w in E('connections') if w['mm2'] == 'Cat 6'}
    have = {r['label_at_both_ends']: r for r in E('leads')}
    bad += [f'leads.csv: the lead {n} is missing or too many' for n in sorted(set(cat) ^ set(have))]
    for n in set(cat) & set(have):
        r, w = have[n], cat[n]
        if any(r[k] != w[k] for k in ('from_device', 'from_terminal', 'to_device', 'to_terminal')):
            bad.append(f'leads.csv: the lead {n} has other ends than wire {n}')
        if r['lead_m'] == 'NONE' or f(r['lead_m']) < f(r['way_m']):
            bad.append(f"leads.csv: the lead {n} is {r['lead_m']} m long, its way {r['way_m']} m")
        far = r['from_device'][:2] != r['to_device'][:2] and 'D' in (r['from_device'] + r['to_device'])
        if far != ('brush entry' in r['route']):
            bad.append(f"leads.csv: the lead {n} goes {r['route']}")
    got = C.Counter()
    for r in X['order.csv']:
        if m := re.fullmatch(r'network lead Cat 6 ([\d.]+) m', r['item']):
            got[float(m[1])] += f(r['quantity'])
    bad += ['order.csv: ' + b for b in leads.short(list(have.values()), got)]
    for item, n in (('UE306', 1), ('DDR-60G-12', 1)):
        if sum(f(r['quantity']) for r in X['order.csv'] if item in (r['item'], r['part_number'])) < n:
            bad.append(f'order.csv: no {item} for the computers')
    # a fault takes away what stands between the first and the last dark drive: the data come from both ends
    rows = {r['fault']: r for r in E('dark')}
    own = {r['drive'].partition('.')[0] for r in E('drives') if r['board'] == 'D4'}
    for b in {r['breaker'] for r in E('drives')}:
        hit = {r['drive'].partition('.')[0] for r in E('drives') if r['breaker'] == b}
        off = [i for i, u in enumerate(names) if u in hit - own]
        cut = set(names[off[0] : off[-1] + 1]) - (hit - own) if off else set()
        say = lambda s: ', '.join(sorted(s)) or 'none'
        r = rows.get(f'breaker {b}')
        if not r or (r['no_supply'], r['dark'], r['cut_off_with_supply']) != (say(hit), say(hit - own), say(cut)):
            bad.append(f'dark.csv: the breaker {b} takes away {say(cut)} besides its own drives, the list says otherwise')  # fmt: skip
    more = {r['fault']: r['other_machines'] for r in E('dark') if r['fault'].startswith('breaker') and r['other_machines'] != 'none'}  # fmt: skip
    bad += [f'dark.csv: with the {k} other machines stand still too: {v}. Change the order of the drives' for k, v in more.items()]  # fmt: skip
    return bad


def modules(P, X, B):
    """The modules that are bought and those that the lists and the program expect."""
    bad, E = [], lambda k: X[f'Electrical/{k}.csv']
    rails = {r['rail'] for r in E('rails')}
    free = {(r['rail'], r['slot'], r['module']) for r in E('empty_modules')}
    A = [a for a in table('Control/address.csv') if a['rail'] in rails]
    for name, kind in KIND.items():
        want = sum(a['module'] == kind and (a['rail'], a['slot'], kind) not in free for a in A)
        got = sum(f(r['quantity']) for r in X['order.csv'] if r['item'] == name)
        if want != got:
            bad.append(f'empty_modules.csv: {want} modules {kind} belong on the rails of the first line, {got:g} are bought')  # fmt: skip
    read = set(re.findall(r"find\('([\w-]+)', '(\w+)'", (CONTROL / 'instruments.py').read_text(encoding='utf-8')))
    for r in E('empty_modules'):
        if not any((a['rail'], a['slot'], a['module']) == (r['rail'], r['slot'], r['module']) for a in A):
            bad.append(f"empty_modules.csv: {r['rail']} has no module {r['module']} in slot {r['slot']}")
        if (r['machine'], r['module']) in read:
            bad.append(f"empty_modules.csv: the program reads the {r['module']} of {r['machine']}")
        W = {w['wire'] for w in table(f"Machines/{r['machine']}/wires.csv") if w['terminal'] == r['module']}
        if W != set(r['wires_that_nobody_lays'].split()):
            bad.append(f"empty_modules.csv: these wires of {r['machine']} end at the {r['module']} that is not there: {sorted(W)}")  # fmt: skip
        for k in ('connections', 'cables', 'own_sensors', 'terminals'):
            for w in X[f'Electrical/{k}.csv']:
                t = ' '.join(map(str, w.values()))
                if r['rail'] in t and re.search(rf"\b{r['module']}\b", t):
                    bad.append(f"{k}.csv: a wire ends at the {r['module']} of {r['rail']}, and it is not there")
    return bad


def faults(put, drop):
    """For --test of firstline.py: each has to be noticed."""
    W, L, D, M = (f'Electrical/{k}.csv' for k in ('connections', 'leads', 'dark', 'empty_modules'))
    back = f'^{leads.PC}$'
    return [
        ('no lead back from the last drive', lambda Y: drop(Y, W, to_device=back, use='^EtherCAT')),
        ('both ends of the ring at one port', lambda Y: put(Y, W, dict(to_terminal='LAN2'), to_device=back, use='^EtherCAT')),  # fmt: skip
        ('the ring leaves a drive out', lambda Y: put(Y, W, dict(from_device='D1-04'), from_device='^D1-05$', use='^EtherCAT')),  # fmt: skip
        ('the house hangs on a port of the drives', lambda Y: put(Y, W, dict(from_device='PC1', from_terminal='LAN1'), from_device='^N1$')),  # fmt: skip
        ('24 V at a computer for 12 V', lambda Y: put(Y, W, dict(from_device='X24C', from_terminal='1.2'), from_device='^X12$', to_device='^PC1$')),  # fmt: skip
        ('a lead of the ring is not on the list of leads', lambda Y: drop(Y, L, to_device=back)),
        ('a lead with the number of another', lambda Y: put(Y, L, dict(to_device='D1-09'), to_device='^D1-08$')),
        ('5 m for the way to the first cabinet', lambda Y: put(Y, L, dict(lead_m='5'), from_device=back)),
        ('a lead to another cabinet without an entry', lambda Y: put(Y, L, dict(route='in the ducts of the cabinet'), to_device=back)),  # fmt: skip
        ('too few short leads', lambda Y: put(Y, 'order.csv', dict(quantity='20'), item=r'^network lead Cat 6 0\.5 m$')),  # fmt: skip
        ('no long lead', lambda Y: drop(Y, 'order.csv', item='^network lead Cat 6 10 m$')),
        ('no network port for the house', lambda Y: drop(Y, 'order.csv', item='^UE306$', who='^(?!.*(?i:cell))')),
        ('a breaker takes away more than the list says', lambda Y: put(Y, D, dict(cut_off_with_supply='none'), fault='^breaker', cut_off_with_supply='^D')),  # fmt: skip
        ('a breaker stops the machines of others', lambda Y: put(Y, D, dict(other_machines='N07'), fault='^breaker')),
        ('the module that the program reads is left out', lambda Y: put(Y, M, dict(machine='E-Harness', rail='E-Harness', slot='4'), machine='^N17$')),  # fmt: skip
        ('one module more is left out than the list says', lambda Y: drop(Y, M, machine='^N17$')),
        ('a wire of a module that is not there', lambda Y: put(Y, M, dict(wires_that_nobody_lays=''), machine='^N17$')),
        ('no module for the test cell', lambda Y: drop(Y, 'order.csv', item='^4-channel load cell transmitter')),
        ('a cable to a module that is not there', lambda Y: Y['Electrical/cables.csv'].append(dict(Y['Electrical/cables.csv'][-1], goes_to='rail N17, LC3', cable='C999'))),  # fmt: skip
    ]
