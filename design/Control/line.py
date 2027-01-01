"""The list of jobs for one product through the whole line, and the sender that starts the machines in order. The list is inputs/line.csv: machine, job, what has to be finished before, what a person does by hand, which verdicts
have to be good. Trays are carried by a person. The machine starts only after the person has confirmed the hand-over on the page.
A person or a robot takes the board on its carrier by the handle from machine to machine along the aisle.
rules: a job is written to the disk before it is sent, and is never sent twice. After a restart every step that was at work waits for a person. A bad verdict or a dropped job stops this product, and nothing after it starts.
A machine that carries the board to others stands still at each of them until that machine has finished and is home again (column "at"). In the first line nobody does: the loader N18 does not reach its neighbours (F226).
inputs/line_loader.csv is the list with N18. It is kept for a line with a loader that reaches them, and test_line.py plays it through.
"""

import csv, json, os, pathlib, re, sys, time

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
B = H.parent
WORD = dict(
    wait='waits',
    before='a person',
    send='next',
    run='at work',
    after='a person',
    back='goes home',
    done='done',
    look='a person must decide',
)


def table(name='line'):
    return list(csv.DictReader(open(B / f'inputs/{name}.csv', encoding='utf-8-sig', newline='')))


def waits(C, T=None):
    """Where a machine has to stand still for its neighbour: machine -> job -> moves done -> step of the line. And what is wrong with the list."""
    sys.path.insert(0, str(B / 'src'))
    T = T or table()
    out, bad, seen = {}, [], set()
    names = {r['step'] for r in T}
    for r in T:
        m, q = r['machine'], r['job']
        if m and (m not in C or not C[m]['moves'].get(q)):
            bad.append(f"{r['step']}: no list {q} in {m}")
            continue
        if not m and not r['before']:
            bad.append(f"{r['step']}: nobody does it")
        bad += [f"{r['step']}: needs {n}, which does not come before it" for n in r['needs'].split() if n not in seen]
        bad += [f"{r['step']}: no machine {n}" for n in r['clear'].split() if n not in C]
        have = {v['check'] for L in C[m].get('looks', {}).get(q, {}).values() for v in L} if m else set()
        bad += [f"{r['step']}: {m} never looks at {k}" for k in r['check'].split('|') if k and k not in have]
        seen.add(r['step'])
        if not r['at']:
            continue
        host, pat = r['at'].split('@')
        h = next((t for t in T if t['machine'] == host), None)
        if not h or h['step'] not in seen:
            bad.append(f"{r['step']}: {host} is not at work before it")
            continue
        k = place(host, h['job'], pat)
        if k is None or not 0 < k < len(C[host]['moves'][h['job']]):
            bad.append(f"{r['step']}: {host} has no place '{pat}'")
            continue
        out.setdefault(host, {}).setdefault(h['job'], {})[str(k)] = r['step']
    return out, bad if len(names) == len(T) else bad + ['two steps with one name']


def place(m, job, pat):
    """How many moves of the list are done when the study has come to the step with this name."""
    import trace

    ev = [''] + [s.get('event', '') for s in trace.run(m)['traces'][job] if 'move' in s]
    at = next((i for i, e in enumerate(ev) if i and re.search(pat, e, re.I)), None)
    if at is None:
        return None
    rows = csv.DictReader(open(B / 'Machines' / m / 'moves.csv', encoding='utf-8-sig', newline=''))
    return sum(s <= at for s in {int(r['step']) for r in rows if r['sequence'] == job})


class Line:
    """One product at a time. tick() runs in the round of the control program, after the machines."""

    def __init__(s, plant, path=None, rows=None):
        s.P, s.T = plant, rows or table()
        s.path = pathlib.Path(path) if path else None
        s.unit, s.st, s.log = '', {}, []
        s.gate = None  # ring.Gate, when a second cable leads to the drives
        s.air = None  # air.Air, when somebody reads the thermometers of the cabinets
        s.away = sorted({r['machine'] for r in s.T if r['machine'] and r['machine'] not in plant.m})
        for m in plant.m.values():
            m.waits = m.cfg.get('waits', {})
        if s.path and s.path.exists():
            d = json.loads(s.path.read_text(encoding='utf-8'))
            s.unit, s.st = d['unit'], d['steps']
            if s.st and set(s.st) != {r['step'] for r in s.T}:
                raise SystemExit(f'{s.unit} was started with the other list of steps. Start the program with that list')
            for n, q in s.st.items():
                if q['state'] in ('send', 'run', 'back'):
                    s._to(n, 'look', 'the program ended during this step. Look at the machine and at the piece')

    def _to(s, n, state, why=''):
        s.st[n].update(state=state, why=why)
        s.log.append((n, state))
        s._keep()

    def _keep(s):
        """On the disk before anything moves. A power cut leaves the old file or the new one, never half of one."""
        if not s.path:
            return
        t = s.path.with_name(s.path.name + '.new')
        with open(t, 'w', encoding='utf-8') as f:
            json.dump(dict(unit=s.unit, steps=s.st), f)
            f.flush()
            os.fsync(f.fileno())
        for _ in range(20):
            try:
                return os.replace(t, s.path)
            except PermissionError:  # only on Windows, where a virus scanner may hold a fresh file for a moment
                time.sleep(0.05)
        os.replace(t, s.path)

    # --- orders of a person. They give '' or why not ---
    def begin(s, unit):
        if s.away:
            return 'these machines are not connected: ' + ', '.join(s.away)
        if s.unit and any(q['state'] != 'done' for q in s.st.values()):
            return f'{s.unit} is not finished'
        if not re.fullmatch(r'[\w-]{1,20}', unit or ''):
            return 'the number of the product is missing'
        if s.gate and (why := s.gate.blocked()):
            return why
        if s.air and (why := s.air.blocked()):
            return why
        s.unit = unit
        s.st = {r['step']: dict(state='wait', times=0, why='') for r in s.T}
        s._keep()
        return ''

    def ok(s, n):
        """The hand work of this step is done."""
        q = s.st.get(n)
        r = next((r for r in s.T if r['step'] == n), None)
        if not q or q['state'] not in ('before', 'after'):
            return 'nothing to confirm here'
        if q['state'] == 'before':
            s._to(n, 'send') if r['machine'] else s._once(r, q)
        else:
            s._home(r, q)
        return ''

    def decide(s, n, what):
        """After a fault: 'again' does the step once more from its hand-over, 'done' says that a person has finished it by hand."""
        q = s.st.get(n)
        r = next((r for r in s.T if r['step'] == n), None)
        if not q or q['state'] != 'look':
            return 'nothing to decide here'
        m = s.P.m.get(r['machine'])
        if m and m.job:
            return 'the machine still has its job: go on or drop it there first'
        if m and s.P.busy(r['machine']):
            return 'the machine is not at home'
        if what == 'done':
            q['times'] = int(r['times']) - 1
            s._once(r, q)
        else:
            s._to(n, 'wait')
        return ''

    def drop(s):
        """Gives up this product. Its machines keep the jobs they have, a person stops them."""
        if any(q['state'] in ('run', 'back') for q in s.st.values()):
            return 'a machine is still at work on it'
        s.unit, s.st = '', {}
        s._keep()
        return ''

    # --- the sender ---
    def _once(s, r, q):
        q['times'] += 1
        s._to(r['step'], 'done' if q['times'] >= int(r['times']) else 'wait')
        if q['state'] == 'done' and r['at']:
            s.P.m[r['at'].split('@')[0]].release = True

    def _home(s, r, q):
        back = r['job'] + ' (way back)'
        if s.P.m[r['machine']].cfg['moves'].get(back):
            q['job'] = back
            s._to(r['step'], 'send')
        else:
            s._once(r, q)

    def _verdicts(s, r, q):
        """All the checks that this step has to pass, from the records since it began."""
        if s.P.eyes is None:
            return ''
        got = {}
        for l in s.P.j.lines[q['line'] :]:
            if l.get('machine') == r['machine'] and 'check' in l:
                got[l['check']] = got.get(l['check'], True) and l['ok'] is True
        return ', '.join(k for k in r['check'].split('|') if k and not got.get(k))

    def tick(s, dt=0.0):
        for r in s.T if s.unit else ():
            n = r['step']
            q = s.st[n]
            m = s.P.m.get(r['machine'])
            if q['state'] == 'wait':
                if all(s.st[k]['state'] == 'done' for k in r['needs'].split()):
                    q.pop('job', None)
                    s._to(n, 'before' if r['before'] else 'send')
            elif q['state'] == 'send':
                host = s.P.m.get(r['at'].split('@')[0]) if r['at'] else None
                q['why'] = (
                    f"{r['machine']} is not ready"
                    if m.state != 'READY' or m.job
                    else (
                        f"{r['at'].split('@')[0]} is not there yet"
                        if host and (host.at_wait != n or host.state != 'RUN')
                        else next((f'{k} is in the way' for k in r['clear'].split() if s.P.busy(k)), '')
                    )
                )
                if (
                    not q['why'] and s.air and not host and not q.get('job')
                ):  # a step that another machine waits for, and the way back, still end what has begun
                    q['why'] = s.air.blocked()
                if q['why']:
                    continue
                job = q.get('job') or r['job']
                q.update(n=len(m.done), line=q['line'] if q.get('job') else len(s.P.j.lines))
                s._to(n, 'back' if q.get('job') else 'run')  # first on the disk, then the order
                if not s.P.ask(r['machine'], job):
                    s._to(n, 'send', f"{r['machine']} refuses the job")
            elif q['state'] in ('run', 'back'):
                if len(m.done) > q['n']:
                    miss = s._verdicts(r, q) if q['state'] == 'run' else ''
                    if q['state'] == 'back':
                        q.pop('job')
                        s._once(r, q)
                    elif miss:
                        s._to(n, 'look', f'no good verdict: {miss}')
                    elif r['after']:
                        s._to(n, 'after')
                    else:
                        s._home(r, q)
                elif not m.job:
                    s._to(n, 'look', 'the job was dropped')
                else:
                    q['why'] = m.latch or m.fault if m.state in ('FAULT', 'NEED_PERSON') else ''

    def view(s):
        """For the page."""
        return dict(
            unit=s.unit,
            steps=[
                dict(
                    step=r['step'],
                    machine=r['machine'],
                    state=s.st[r['step']]['state'],
                    word=WORD[s.st[r['step']]['state']],
                    times=f"{s.st[r['step']]['times']} of {r['times']}",
                    why=s.st[r['step']]['why'],
                    text=r.get(s.st[r['step']]['state'], ''),
                )
                for r in (s.T if s.unit else ())
            ],
        )


if __name__ == '__main__':
    import products

    P = products.join(json.loads((H / 'plant.json').read_text(encoding='utf-8')))['machines']
    wrong = 0
    for name in ('line', 'line_loader'):
        w, bad = waits(P, table(name))
        wrong += len(bad)
        print(f'{name}:', len(table(name)), 'steps, places to wait', w, '| wrong:', bad)
    sys.exit(1 if wrong else 0)
