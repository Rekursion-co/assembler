"""Steps in which no axis moves: heat, cool, wait, and outputs that belong to them. Reads inputs/recipes.csv and Electrical/heaters.csv and puts into plant.json
recipe: list of moves -> number of moves done before -> orders, one after the other
heaters: the switches, sensors and limit of each heater
Where an order stands is found by the name of the study step. A recipe is used in a list only if its first step and all steps of heating are in it: nothing gets hot that the list does not also let cool.
"""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
sys.path.insert(0, str(B / 'src'))
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
RULES = rd(B / 'inputs/recipes.csv')
HEATERS = rd(B / 'Electrical/heaters.csv') if (B / 'Electrical/heaters.csv').exists() else []
SWITCH = ' power switch'  # the electronic relay that sets the power. The output with the name of the heater itself closes its two contactors
OUTPUTS = {(r['machine'], r['what']) for r in RULES if r['do'] in ('on', 'off')} | {
    (h['machine'], h['heater'] + x) for h in HEATERS for x in ('', SWITCH)
}


def orders(rules, events, steps):
    """events: name of each study step, the first is empty. steps: numbers of the steps that hold a move."""
    find = lambda pat, a=0: [i for i, e in enumerate(events) if i > a and re.search(pat.lstrip('*'), e, re.I)]
    begin = find(rules[0]['start'])
    if not begin or any(r['do'] == 'heat' and not find(r['at'], begin[0] - 1) for r in rules):
        return {}
    out = C.OrderedDict()
    for r in rules:
        hit = find(r['at'], begin[0] - 1)
        hit = hit if r['at'][0] == '*' else hit[:1]
        for k in sorted({sum(x < i for x in steps) for i in hit}) or [len(steps)]:
            q = dict(do=r['do'], what=r['what'])
            q.update(
                {
                    n: float(r[c])
                    for n, c in dict(value='value', rate='rate_K_s', hold='hold_s', most='most_s').items()
                    if r[c]
                }
            )
            out.setdefault(str(k), []).append(q)
    return out


def heaters(m):
    T = [t for f in sorted((B / 'Machines' / m).glob('terminals*.csv'))[:1] for t in rd(f)]
    at = lambda kind, use: next([t['slot'], int(t['channel'])] for t in T if t['terminal'] == kind and t['use'] == use)
    return {
        h['heater']: dict(
            main=at('RL8', h['heater']),
            power=at('DIO8', h['heater'] + SWITCH),
            sensors=[at('TC1', f"{h['heater']} {i}") for i in (1, 2)],
            limit=float(h['limit_C']),
            watts=float(h['watts']),
        )
        for h in HEATERS
        if h['machine'] == m
    }


def short(c):
    """The same orders with little heat and short waits, for tests that are about something else. test_process.py runs the real ones."""
    for L in (L for q in c.get('recipe', {}).values() for L in q.values()):
        for r in L:
            if r['do'] == 'heat':
                r.update(value=32.0, rate=3.0, hold=0.5)
            elif r['do'] == 'cool':
                r.update(value=45.0)
            elif r['do'] == 'wait':
                r.update(value=1.0)
    return c


def main():
    import trace

    P = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    by = C.defaultdict(list)
    [by[r['machine']].append(r) for r in RULES]
    n = C.Counter()
    for m, c in P['machines'].items():
        c.pop('recipe', None)
        c.pop('heaters', None)
        if m not in by:
            continue
        c['heaters'] = heaters(m)
        c['recipe'] = {}
        # outputs that a recipe switches
        T = [t for f in sorted((B / 'Machines' / m).glob('terminals*.csv'))[:1] for t in rd(f)]
        outs = {
            t['use']: [t['slot'], int(t['channel'])]
            for t in T
            if t['terminal'] == 'RL8' and int(t['channel']) <= 8 or t['terminal'] == 'DIO8' and int(t['channel']) > 8
        }
        mv = rd(B / 'Machines' / m / 'moves.csv')
        for name, tr in trace.run(m)['traces'].items():
            events = [''] + [s.get('event', '') for s in tr if 'move' in s]
            steps = sorted({int(r['step']) for r in mv if r['sequence'] == name})
            q = orders(by[m], events, steps)
            for L in q.values():
                for r in L:
                    if r['do'] in ('on', 'off'):
                        r['out'] = outs[r['what']]
                    n[r['do']] += 1
            if q:
                c['recipe'][name] = q
    (H / 'plant.json').write_text(json.dumps(P, indent=0), encoding='utf-8')
    print('recipes', {m: list(c['recipe']) for m, c in P['machines'].items() if 'recipe' in c}, dict(n))


if __name__ == '__main__':
    main()
