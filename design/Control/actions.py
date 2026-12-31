"""When every switched output goes on and off, step by step, in every move list. What holds a piece is named in inputs/holds.csv: which magnet or valve, which axis carries it, and at which steps
it goes on and off. test_process.py compares that table with the way every piece really goes. A list that stops half way with a piece in the air is a trial for the computer: it keeps the piece, and
the real machine refuses to start it (plant.json: half).
rule: hold (holds.csv), whole list (pumps, lamps, readers, heat), drive brake, measure (scanned by the instrument at the end), open (needs a decision by a person).
"""

import csv, json, pathlib, re, sys, collections as C

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
sys.path.insert(0, str(B / 'src'))
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))
KIND = (
    (r'magnet|coupler|FluxLatch|magnetic holder', 'magnet'),
    (r'vacuum valve', 'valve'),
    (r'pump', 'pump'),
    (r'strobe|darkfield|light|reader|imager|laser|vacuum scorer|driver|recorder', 'look'),
    (r'heater|chuck|cooling', 'heat'),
    (r'brake', 'brake'),
    (r'contact \d+|test module', 'measure'),
)
# decided by hand on 23 Dec 2026, because no work piece shows it: machine, output: (what happens at which study step), why. An empty list means the contact stays spare and is not wired.
SET = {
    ('N08', 'N08/F6 index peel and waste cassette 7 up'): (
        [('Prove magnetic capture', 'on')],
        'winds up the cover film as long as the machine works. The rings slip, so it only takes what the tip has pulled off',
    ),
    ('N08', 'N08/F6 index peel and waste cassette 7 down'): ([], 'the film is never wound back: spare'),
    ('N08', 'N08/F6 index peel and waste cassette 7 brake'): ([], 'the worm holds without a brake: spare'),
    ('N15', 'feed NC valve'): ([], 'see SERVE'),
    ('N15', 'return NC valve'): ([], 'see SERVE'),
    ('N19', 'N19/F8 Peel and print cassette start'): (
        [('Clamp and print serialized bridge', 'pulse')],
        'one pulse is one label: the board of our own motor M20F turns the roll on by 25 mm, 0.85 of a turn in half a second, and stops by itself. The camera reads the label afterwards',
    ),
    ('N19', 'N19/F8 Peel and print cassette direction'): ([], 'the roll turns one way only: spare'),
    ('L-Issue-rack', 'L-Issue-rack/F4 pressure sensor start'): (
        [],
        'a pressure switch needs no order: its contact on input 2 says "vacuum holds". Spare',
    ),
    ('L-Issue-rack', 'L-Issue-rack/F4 pressure sensor direction'): ([], 'as above: spare'),
}
SET['N16', 'SPI projector'] = (
    [('^SPI datum', 'on'), ('^Integrate heights', 'off')],
    'shines its fixed line pattern on the paste while the SPI camera looks. The height follows from the shift of the lines. It is dark before, so it does not disturb the look at the marks',
)
SET['N13', 'Vacuum valve'] = (
    [('^Lift rail', 'hold'), ('^Log example node', 'off')],
    'a person carries the cups, the machine switches the vacuum and proves it before anything is lifted. The two halves and the rail one after the other: list "rail" of products.py',
)
# the machine stands still and serves until somebody releases it. Both valves are closed without power. The feed closes first; the return stays open until both pressures are gone, then the sockets may part
SERVE = {
    'N15': dict(
        at='disconnect inspect',
        first='feed NC valve',
        last='return NC valve',
        pressure=('feed pressure', 'return pressure'),
        empty_uA=4300,
        broken_uA=3600,
        most_s=60.0,
        text='coolant is connected',
    )
}


HOLDS = {(r['machine'], r['output']): r for r in rd(B / 'inputs/holds.csv')}
DONE = {}


STAYS = 10**6


def holding(r, ev, end, k_of):
    """When a magnet or valve of holds.csv goes on and off in one list: (on, off) as numbers of moves done before. Off is None when the list stops while the piece is still held, and STAYS when it is meant to stay held between two jobs."""
    find = lambda pat, last: [last] * bool({'START', 'END'} & set(pat.split('|'))) + [
        k_of(i) for i, e in enumerate(ev) if i and re.search(pat, e, re.I)
    ]
    out = []
    offs = find(r['off_at'], end)
    for k in sorted(set(find(r['on_at'], 0))):
        if not out or out[-1][1] is not None and k >= out[-1][1]:
            stays = r['stays'] and any(k_of(i) >= k and re.search(r['stays'], e, re.I) for i, e in enumerate(ev) if i)
            out.append((k, min([q for q in offs if q > k], default=STAYS if stays else None)))
    return out


def main():
    import trace
    import recipes

    P = json.loads((H / 'plant.json').read_text(encoding='utf-8'))
    rows = []
    n = C.Counter()
    ax = C.defaultdict(set)
    [ax[x['machine']].add(x['group']) for x in rd(B / 'data/axes.csv') if x['type'] != 'passive']
    for m, c in P['machines'].items():
        T = [t for f in sorted((B / 'Machines' / m).glob('terminals*.csv'))[:1] for t in rd(f)]
        O = []
        for t in T:
            ch = int(t['channel'])
            out = t['terminal'] == 'DIO8' and ch > 8 or t['terminal'] == 'RL8' and ch <= 8 or t['terminal'] == 'RL16'
            if out and not re.match(rf'(N02-\d+ )?{re.escape(m)}/[XYZR]\d', t['use']):
                O.append((t['slot'], ch, t['use'], next((k for p, k in KIND if re.search(p, t['use'], re.I)), 'open')))
        lev = next(
            (
                (t['slot'], int(t['channel']))
                for t in T
                if t['terminal'] == 'AI8' and re.search('vacuum.*(level|sensor|pressure)', t['use'], re.I)
            ),
            None,
        )
        c['acts'] = {}
        c.pop('serve', None)
        c.pop('half', None)
        c['brakes'] = [[s, ch] for s, ch, u, k in O if k == 'brake']
        if not O:
            continue
        tr = trace.run(m)['traces']
        for name, seq in c['moves'].items():
            if '(way back)' in name:
                continue
            ev = [''] + [s.get('event', '') for s in tr[name] if 'move' in s]
            steps = sorted({int(r['step']) for r in rd(B / 'Machines' / m / 'moves.csv') if r['sequence'] == name})
            E = [ev[x] for x in steps if x < len(ev)]
            k_of = lambda s: sum(x < s for x in steps)
            end = len(seq)
            A = C.defaultdict(list)
            half = any(
                j is None for (m_, _), h in {**HOLDS, **DONE}.items() if m_ == m for _, j in holding(h, ev, end, k_of)
            )
            if half:
                c.setdefault('half', []).append(name)
            if m in SERVE:
                q = SERVE[m]
                w = lambda u, kind: next(
                    [t['slot'], int(t['channel'])]
                    for t in T
                    if t['use'] == u and t['terminal'] == kind and (kind != 'DIO8' or int(t['channel']) > 8)
                )
                k_ = next((k_of(i) for i, e in enumerate(ev) if i and re.search(q['at'], e, re.I)), None)
                if k_ is not None:
                    c.setdefault('serve', {})[name] = {
                        str(k_): dict(
                            first=w(q['first'], 'DIO8'),
                            last=w(q['last'], 'DIO8'),
                            pressure=[w(u, 'AI8') for u in q['pressure']],
                            **{z: q[z] for z in ('empty_uA', 'broken_uA', 'most_s', 'text')},
                        )
                    }
            at_ = lambda pat: next((k_of(i) for i, e in enumerate(ev) if i and re.search(pat, e, re.I)), None)
            for sl, ch, use, k in O:
                if (m, use) in recipes.OUTPUTS:
                    rows.append(
                        dict(
                            machine=m,
                            sequence=name,
                            before_step='',
                            study_step='',
                            output=use,
                            action='',
                            rule='recipe',
                            wait='',
                        )
                    )
                    continue
                if (m, use) in SET:
                    k = 'decided'
                a = lambda at, do, **w: (
                    A[at].append(dict(out=[sl, ch], do=do, **w)),
                    rows.append(
                        dict(
                            machine=m,
                            sequence=name,
                            before_step=at + 1 if at < end else 'end',
                            study_step=E[at] if at < len(E) else 'end',
                            output=use,
                            action=do,
                            rule=(
                                'hold'
                                if k in ('magnet', 'valve')
                                else 'whole list' if k in ('pump', 'look', 'heat') else k
                            ),
                            wait='vacuum' if w.get('level') else '',
                        )
                    ),
                )
                if k == 'decided':
                    W = [(at_(p_), d_) for p_, d_ in SET[m, use][0]]
                    [
                        a(q_, 'on', level=lev) if d_ == 'hold' else a(q_, d_) for q_, d_ in W if q_ is not None
                    ]  # hold: a piece hangs on it, so the vacuum has to be there first
                    on_ = any(d_ in ('on', 'hold') and q_ is not None for q_, d_ in W)
                    if on_ and not any(d_ == 'off' and q_ is not None for q_, d_ in W):
                        a(end, 'off')  # a list that breaks off earlier still closes it
                    if not any(q_ is not None for q_, _ in W):
                        rows.append(
                            dict(
                                machine=m,
                                sequence=name,
                                before_step='',
                                study_step='',
                                output=use,
                                action='',
                                rule='serves until released' if m in SERVE else 'spare' if not SET[m, use][0] else k,
                                wait='',
                            )
                        )
                elif k in ('magnet', 'valve'):
                    two = re.search(r'^(.*) ([12])$', use) if k == 'magnet' else None
                    h = HOLDS.pop((m, two[1] if two else use), None) or DONE.get((m, two[1] if two else use))
                    if h is None:
                        rows.append(
                            dict(
                                machine=m,
                                sequence=name,
                                before_step='',
                                study_step='',
                                output=use,
                                action='',
                                rule='open',
                                wait='',
                            )
                        )
                        continue
                    DONE[m, h['output']] = h
                    for i, j in holding(h, ev, end, k_of):
                        if (
                            two and two[2] == '1'
                        ):  # contact 1 locks, contact 2 lets go: a pulse each, no power in between
                            a(
                                i,
                                'pulse',
                                **(
                                    {}
                                    if j == STAYS
                                    else dict(frees=next([s_, c_] for s_, c_, u_, _ in O if u_ == two[1] + ' 2'))
                                ),
                            )
                        elif two:
                            j in (None, STAYS) or a(j, 'pulse')
                        else:
                            a(i, 'on', level=lev) if h['wait'] else a(i, 'on')
                            j is None or a(j, 'off')
                elif k in ('pump', 'look', 'heat'):
                    a(0, 'on')
                    half and k == 'pump' or a(end, 'off')
                elif k in ('measure', 'open'):
                    rows.append(
                        dict(
                            machine=m,
                            sequence=name,
                            before_step='',
                            study_step='',
                            output=use,
                            action='',
                            rule=k,
                            wait='',
                        )
                    )
                n[k] += 1
            c['acts'][name] = {str(k): v for k, v in A.items()}
    assert not HOLDS, ('holds.csv names outputs that do not exist', list(HOLDS))
    (H / 'plant.json').write_text(json.dumps(P, indent=0), encoding='utf-8')
    with open(H / 'actions.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    one = {(r['machine'], r['output']): r['rule'] for r in rows}
    print(
        'outputs',
        len(one),
        dict(C.Counter(one.values())),
        '| orders',
        sum(bool(r['action']) for r in rows),
        '| for a person to decide:',
        sorted({f'{m}: {o}' for (m, o), r in one.items() if r == 'open'}),
    )
    return rows


if __name__ == '__main__':
    main()
