"""The list of work of each cell: takes one job after the other, gives it to the units, counts pieces, scrap and time. Kept on the disk like the list of the line.

Gauge, Lathe and Mill have one unit each and do one job at a time. In the motor cell several motors are on the way at once: each goes through the pieces of its played list
(jobs.phases). A piece starts when its unit is free, when everything before it is finished, and when all stations that it touches are free or already hold this motor.
Before a motor takes a station the list looks whether all motors on the way can still be finished one after the other. If not it waits. So they never block each other.
"""

import json, pathlib, time, collections as C

import care, cells, disc, jobs, longbed

DONE = ('done', 'scrap', 'refused', 'skipped')


def fits(q, spec):
    """'' or why this job must not run: only what was played on the computer, or lies between two played lists."""
    name = spec['list']
    if q['cell'] == 'Gauge' and name not in q['played']:
        return q['lists'].why(name)  # partlists.py has looked at it
    if q['cell'] == 'LongMill' and longbed.made(name):
        why = longbed.refused(q, spec)
        if why:
            return why
    elif name not in q['lists'] and not (name == 'mill' and spec.get('par', {}).get('pallets')):
        return 'its moves have not gone through the collision check yet'
    if name in q['lists'] and name not in q['played'] and name not in q.get('turned', ()):  # those were all played
        why = cells.between(q, name)
        if why:
            return why
    try:
        if q['cell'] == 'Motors':
            for i, c in enumerate(jobs.phases(q, name)):
                if i in jobs.parts_of(q, spec):
                    cells.make(q, c['unit'], part(q, spec, c))
        else:
            cells.make(q, next(iter(q['units'])), spec)
    except (ValueError, KeyError, OSError, StopIteration, IndexError) as e:
        return str(e) if isinstance(e, (ValueError, OSError)) else f'{type(e).__name__}: {e}'
    return ''


def part(q, spec, c):
    A = q['units'][c['unit']]
    par = spec.get('par', {})
    if c['unit'] == 'press':
        piece = jobs.lies(q, spec['list'], c['a'], 'press')
        par = par | dict(piece=piece + ' stack')
        if piece != 'stator' and 'rotor_high' in par:
            par['high'] = par['rotor_high']
    return dict(list=spec['list'], rows=[c['a'], c['b']], par=par, at={n: z for n, z in jobs.pose(q, spec['list'], c['a']).items() if n in A})  # fmt: skip


def first_line(q, nc=None):
    """The work of this cell for the first line, in the order in which it is done: [(name, spec, minutes)].
    One metal after the other, because each has its own tray for dust or chips, and the same size again and again, because then no tool changes.
    nc: folder of the milling programs. They are not in the repository, finding F04."""
    W = q['work']
    if q['cell'] == 'Mill':
        out = []
        for job in disc.in_jobs([w[2] | dict(name=w[0], minutes=w[3]) for w in W]):
            own = [{k: v for k, v in one.items() if k not in ('metal', 'minutes')} | dict(nc=str(nc) if nc else '') for one in job]  # fmt: skip
            par = dict(metal=job[0]['metal'], pallets=own)
            minutes = round(sum(one['minutes'] for one in job), 1)
            out.append((', '.join(one['name'] for one in job), dict(list='mill', pieces=len(job), par=par), minutes))
        return out
    if q['cell'] == 'LongMill':  # one metal after the other: between them stands the cleaning of the bed
        # and the loads on second strips together: at the end of the aluminium and at the beginning of the steel, so a person puts them on once
        W = sorted(W, key=lambda w: (w[2]['metal'], w[2].get('up', 0) * (1 if w[2]['metal'] == 'alu' else -1)))
        return [(w[0], dict(list=w[1], pieces=1, par=w[2] | dict(nc=str(nc) if nc else '')), w[3]) for w in W]
    first = {}
    key = lambda w: (w[2].get('metal', ''), w[2].get('wheel', ''), w[2].get('d', w[1]), w[2].get('lead', 0))
    for w in W:
        first.setdefault(key(w), len(first))
    metal = {}
    for w in W:
        metal.setdefault(w[2].get('metal', ''), len(metal))
    tight = q['lists'].narrow if q['cell'] == 'Gauge' else lambda n: False
    L = sorted(W, key=lambda w: (metal[w[2].get('metal', '')], tight(w[1]), first[key(w)]))
    if (
        q['cell'] == 'Gauge'
    ):  # what the probe shows drifts, so a bore of the inspection plan wants the master rings just before
        rings, L_ = next(w for w in W if w[1].startswith('plate with')), L
        own = [w for w in L_ if w[1] in q['played']]  # the masters and the first piece
        L = own[:]
        for w in L_:
            if w not in own:
                bore = any(q['sizes'][n]['kind'] == 'bore' for n in w[2].get('sizes', '').split() if n in q['sizes'])
                L += [rings, w] if bore and not q['lists'].why(w[1]) else [w]
    out = [(name, dict(list=l, par=par), minutes) for name, l, par, minutes, _ in L]
    if q['cell'] == 'Motors':
        # one rotor of each kind that the cell joins comes first, then the small motors: until they are done the glue of these rotors is hard
        joins = lambda spec: any(r[2] == 'driver over a screw' for r in q['lists'][spec['list']])
        kinds = {spec['par']['motor']: spec for _, spec, _ in out if joins(spec)}
        alone = sorted(kinds.items(), key=lambda k: k[1]['list'].removesuffix('B'))
        out = [(f'First rotor of {k}', spec | dict(par=spec['par'] | dict(only='rotor')), 0) for k, spec in alone] + sorted(out, key=lambda w: joins(w[1]))  # fmt: skip
    return out


def shop(cell, path=None):
    return dict(Motors=Flow, Axis=Pair).get(cell.q['cell'], Shop)(cell, path)


class Shop:
    def __init__(s, cell, path=None):
        s.cell, s.plant = cell, cell.plant
        s.path = pathlib.Path(path) if path else None
        s.L = []
        s.going = False  # a person starts the list
        s.now = s.saved = 0.0
        s.home = None  # units that have to go home after a dropped job
        s.said = ''
        s.air = None  # air.Air: how warm the cabinets are
        s.care = care.Care(cell.name, s.keep)  # what somebody has to look at now and then
        if s.path and s.path.exists():
            for l in s.path.read_text(encoding='utf-8').splitlines():
                try:
                    r = json.loads(l)
                except ValueError:
                    continue  # a line cut short by a power cut
                if 'coil' in r:
                    s.cell.coil = r['coil']
                elif 'wire' in r and 'nr' not in r:
                    s.cell.wire = r['wire']
                elif 'care' in r and 'nr' not in r:
                    s.care.heard(r)
                elif r['nr'] < len(s.L):
                    s.L[r['nr']].update(r)
                elif r['nr'] == len(s.L) and 'spec' in r:
                    s.L.append(r)
        s.cell.keep = lambda mm: s.keep(dict(coil=mm))
        s.cell.note = s.keep
        s.found()

    def found(s):
        """After a new start: the units know from their own records what they were doing."""
        m = next(iter(s.cell.m.values()))
        for r in s.L:
            has = m.job and (m.spec or {}).get('nr') == r['nr'] and not m.spec.get('home')
            if r['state'] == 'waits' and has:
                s.set(r, 'runs')
            elif r['state'] == 'runs' and not m.job and s.ended(m, r['nr']):
                m.results = m.ended['results']  # finished: the next round counts it
            elif r['state'] == 'runs' and not has:
                s.set(r, 'look', 'the program stopped just when this job began or ended: look whether the piece is finished, then press Done or Again')  # fmt: skip

    def ended(s, m, nr, chunk=None):
        q = m.ended or {}
        return (q.get('nr'), q.get('chunk')) == (nr, chunk)

    # --- the list ---
    def keep(s, r):
        if s.path:
            with open(s.path, 'a', encoding='utf-8', newline='\n') as f:
                f.write(json.dumps(r) + '\n')

    def add(s, name, spec, minutes=0.0, why=None, look=None):
        """'' or why this job cannot be made. look: name in cells/care.csv, for a job that makes nothing and only shows that the cell is well."""
        why = fits(s.cell.q, spec) if why is None else why
        r = dict(nr=len(s.L), name=name, spec=spec, state='refused' if why else 'waits', why=why, minutes=minutes, seconds=0.0, results=[], **(dict(care=look) if look else {}))  # fmt: skip
        s.L.append(r)
        s.keep(r)
        return why

    def set(s, r, state, why=''):
        r.update(state=state, why=why)
        s.keep(
            {k: r[k] for k in ('nr', 'state', 'why', 'seconds', 'results')}
            | {k: r[k] for k in ('chunks', 'cooled') if k in r}
        )
        if r.get('care') and state in ('done', 'scrap'):
            s.care.note(r['care'], state == 'done', 'job')

    def first_line(s, nc=None):
        """Puts the work of the first line on the list. Jobs that cannot run yet are refused with the reason, so nobody waits for them."""
        seen, n = {}, C.Counter()
        for name, spec, minutes in first_line(s.cell.q, nc):
            k = json.dumps(spec, sort_keys=True)
            if k not in seen:
                none = s.cell.q['cell'] in ('Mill', 'LongMill') and not nc
                seen[k] = longbed.refused(s.cell.q, spec) if longbed.made(spec['list']) else ''
                seen[k] = seen[k] or 'the milling programs are not here: name their folder (finding F04)' * none
                seen[k] = seen[k] or fits(s.cell.q, spec)
            s.add(name, spec, minutes, seen[k])
            n[seen[k]] += spec.get('pieces', 1)
        return dict(can=n.pop('', 0), cannot=sum(n.values()), why=dict(n.most_common(4)))

    def again(s, nr):
        """The same piece once more, for example after scrap."""
        r = s.L[nr]
        if r['state'] == 'look':
            s.set(r, 'scrap', 'made again')
        return s.add(r['name'] + ' again', r['spec'], r['minutes'], look=r.get('care'))

    def skip(s, nr):
        if s.L[nr]['state'] == 'waits':
            s.set(s.L[nr], 'skipped')

    def finished(s, nr, good=True):
        """A person has looked at a piece that the program could not judge."""
        if s.L[nr]['state'] == 'look':
            s.set(s.L[nr], 'done' if good else 'scrap')

    def run(s):
        return [r for r in s.L if r['state'] == 'runs']

    def next(s):
        L = [r for r in s.L if r['state'] == 'waits']
        return next((r for r in L if r.get('care')), L[0] if L else None)

    def watch(s, m):
        s.care.watch(lambda n: None if m.bus.lost(tuple(m.sig[n]['at'])) else m.sees(n))

    def waits_for_look(s, r):
        """True when this job must not begin yet, because a look at the cell comes first. The cell does by itself what it can."""
        if s.air and s.air.blocked() or s.care.stops(but=r.get('care')):
            return True
        job = s.care.job()
        if job and not r.get('care'):
            if not s.run():
                why = s.add(job['name'], dict(list=job['what'], par={}, pieces=0), look=job['name'])
                if why:
                    s.care.note(job['name'], False, why)
            return True
        s.care.begins()
        return False

    def count(s):
        n = C.Counter()
        for r in s.L:
            n[r['state']] += r['spec'].get('pieces', 1)
        return dict(
            done=n['done'],
            scrap=n['scrap'],
            left=n['waits'] + n['runs'],
            look=n['look'],
            refused=n['refused'],
            hours=round(sum(r['seconds'] for r in s.L) / 3600, 2),
            planned_h=round(sum(r['minutes'] for r in s.L if r['state'] == 'waits') / 60, 1),
        )

    # --- the work ---
    def free(s, m):
        return m.state == 'READY' and not m.job and not m.hand and not m.check and not s.cell.visit

    def begin(s, m, name, spec):
        """Gives a job to a unit. '' or why not."""
        try:
            why = m.give(name, spec)
        except (ValueError, OSError, KeyError) as e:
            return str(e)
        if why or not s.plant.ask(m.name, name):
            return why or 'the unit does not take the job: look at its page'
        if 'nr' in spec:  # in the record before the list says that it runs: a job without a record has never begun
            m.j.put(machine=m.name, job=m.job, step=0, at=dict(m.goal))
        return ''

    def tick(s, dt):
        s.now += dt
        m = next(iter(s.cell.m.values()))
        s.watch(m)
        r = next(iter(s.run()), None)
        if s.home:
            return s.go_home()
        if r:
            if m.state == 'RUN' or s.cell.visit:
                r['seconds'] = round(r['seconds'] + dt, 3)
            r['results'] = list(m.results)
            if m.job is None and not s.ended(m, r['nr']):
                return s.off(r)
            if m.job is None and m.state == 'READY':
                bad = [q for q in r['results'] if not q['ok']]
                own = s.keeps_bad(r)
                s.set(
                    r,
                    'done' if not bad else 'look' if own else 'scrap',
                    '; '.join(q.get('why') or f"{q['what']} is {q['off']:+.3f} mm off" for q in bad or [q for q in r['results'] if 'hand' in q]),  # fmt: skip
                )
            return
        r = s.next()
        if s.going and r and s.free(m) and not s.waits_for_look(r):
            why = s.begin(m, f"{r['nr']} {r['name']}", r['spec'] | dict(nr=r['nr']))
            if why:
                s.set(r, 'refused', why)
            else:
                s.set(r, 'runs')

    def keeps_bad(s, r):
        """A person looks at this one before anybody throws it away: a master of the gauge cell."""
        return r['spec']['list'] in s.cell.q.get('stand', {}).get('masters', ())

    def drop(s, nr=None):
        """The job on the way becomes scrap. '' or why not now."""
        r = s.L[nr] if nr is not None else s.hit()
        if r is None or r['state'] != 'runs':
            return 'nothing to drop'
        M = [m for m in s.cell.m.values() if m.job and (m.spec or {}).get('nr') == r['nr']]
        if any(m.state in ('RUN', 'STOPPING') for m in M):
            return 'press Stop first'
        s.cell.visit = None
        if 'hall' in s.cell.m:
            s.cell.m['hall'].hold = ''  # air and heat hold no piece: nothing to look at
        old = (
            s.home['places'] + ' and ' if s.home and not s.home['asked'] else ''
        )  # nobody has taken out the pieces of the one before
        s.home = dict(nr=r['nr'], units=[m.unit for m in M], asked=False, places=old + s.places(r))
        for m in M:
            m.re, m.run, m.tau = None, None, 0.0
            m.drop()
            m.guards = {}
        s.set(r, 'scrap', 'dropped by a person')
        return ''

    def hit(s):
        """The job that has to be dropped when nobody names one: the one whose unit stands at an unknown place, or the first one."""
        nr = next((m.spec['nr'] for m in s.cell.m.values() if m.stray and m.spec and 'nr' in m.spec), None)
        return next((r for r in s.run() if r['nr'] == nr), next(iter(s.run()), None))

    def stays(s, m):
        """This unit does not go home after a dropped job, because it holds a piece of another one."""
        return False

    def off(s, r):
        """A unit no longer has its job, and it did not finish it: somebody has taken it over in hand mode. Without this look the step would count as done."""
        s.going = False
        s.drop(r['nr'])

    def places(s, r):
        return s.cell.name

    def go_home(s):
        """After a dropped job: a person takes the pieces out, then each unit goes home over ways that were played."""
        h = s.home
        M = [s.cell.m[u] for u in h['units']]
        first = s.cell.m.get('hand') or next(iter(s.cell.m.values()))
        if not h['asked']:
            if s.cell.visited(
                first,
                dict(
                    say=f"Take the work, loose pieces and tools of the dropped job out of: {h['places']}. Shut the hatches"
                ),
            ):
                h['asked'] = True
            return
        for m in M:
            if s.cell.visit or m.hand or m.stray:
                return
            nr = (m.spec or {}).get('nr') if m.job else None
            if s.stays(m) or nr not in (None, h['nr']):  # it stands in the work of another motor and waits for Go on
                continue
            if m.job or m.state != 'READY':
                return
            if all(abs(z) < 0.1 for n, z in m.goal.items() if not s.cell.q['units'][m.unit][n].get('feed')):
                continue
            spec = m.way_home()
            why = 'no played way leads home from here' if spec is None else s.begin(m, 'way home', spec)
            if why:
                s.said = f'{m.name}: {why}. Bring its axes home in hand mode'
            return
        s.home, s.said = None, ''

    def words(s):
        """What the list does now, in one sentence."""
        if s.said:
            return s.said
        if s.home:
            return 'goes home after a dropped job'
        look = [r for r in s.L if r['state'] == 'look']
        if look:
            return f"{look[0]['name']}: {look[0]['why']}"
        R_, n = s.run(), s.next()
        if R_:
            return ', '.join(r['name'] for r in R_)
        if n and s.going and s.air and (why := s.air.blocked()):
            return why
        if n and s.going and s.care.stops(but=n.get('care')):
            return s.care.stops(but=n.get('care'))
        return (
            'the list is finished'
            if not n
            else f"next: {n['name']}" + ('' if s.going else '. Press Go to start the list')
        )


class Pair(Shop):
    """The axis cell: its table has two places. A tray is worked in one of them, and when the next one comes the finished one goes out from the other, on the same trip of the lift. Its record says which tray lies where, and the sensors of the places have to agree."""

    lift = None  # the list of the tray lift. With it each job orders the trip that it needs
    trip = None  # a trip that waits: while the shutter looks for its home switch it opens by 2 mm, and that takes the power of the lift away

    def unit(s):
        return next(iter(s.cell.m.values()))

    def keeps_bad(s, r):
        return True  # an axis with a bad screw is no scrap: a person puts it right

    def finished(s, nr, good=True):
        """The person has also looked at the home mark, when it was the first axis of its kind. The next ones are compared with it."""
        r = s.L[nr]
        if r['state'] == 'look' and good:
            m = s.unit()
            new = {q['kind']: q['off'] for q in r['results'] if 'kind' in q}
            if new:
                m.homes |= new
                m.j.put(machine=m.name, job=m.job, step=m.k, at=dict(m.goal))
        super().finished(nr, good)

    def places(s, r):
        return 'both places of the table. Take both trays out, also a finished one'

    def go_home(s):
        asked = s.home['asked']
        super().go_home()
        if s.home and s.home['asked'] and not asked:
            s.unit().lying = {}

    def tick(s, dt):
        m = s.unit()
        if s.going and m.lying and not s.home and not s.run() and not s.next() and s.free(m):
            n, name = next(iter(m.lying.items()))
            s.add('the last tray goes out', dict(list=f'tray of place {n}', par={}, pieces=0), 1.0)
        if s.trip and m.job and m.refs is not None and not m.refs:
            s.lift.add(*s.trip, 5.6)
            s.trip = None
        super().tick(dt)

    def begin(s, m, name, spec):
        """Chooses the place, and orders the trip of the lift that this job needs."""
        if m is not s.unit() or spec.get('home') or spec['list'] not in s.cell.q['lists']:
            return super().begin(m, name, spec)
        out = [int(n) for n in m.lying]
        if spec['list'].startswith('tray of'):
            trip = 'down'
        else:
            free = [p for p in (1, 2) if p not in out]
            if not free:
                return 'both places of the table are taken: take a tray out first'
            p, trip = free[0], 'both' if out else 'up'
            kind = spec['list']
            spec = spec | dict(list=kind if p == 1 else f'{kind}, place 2', par=spec.get('par', {}) | dict(place=p, out=out[0] if out else 0))  # fmt: skip
        why = super().begin(m, name, spec)
        if not why and s.lift:
            s.trip = f'{trip}: {name}', dict(
                list=s.lift.cell.q['work'][0][1], par=dict(trip=trip, lay=spec.get('par', {}).get('lay', '')), pieces=0
            )
        return why


def pair(shops):
    """The lists of the axis cell and of its lift, when both run in one program: names -> list."""
    if 'Axis' in shops and 'Lift' in shops:
        shops['Axis'].lift = shops['Lift']


class Flow(Shop):
    """Several motors at once in the motor cell."""

    MOST = 4  # motors on the way
    CALM = 1.0  # s without anything new: then nothing else can go on without a person
    STAYS = 300.0  # s that a person stays after the last Done. In this time the cell asks for the next things at once
    MINUTES = dict(grind=4.0, hand=5.0)  # that a person needs for the work at these stations, and TASK at the others
    TASK, DOOR = 2.0, 0.4  # min, and to open and shut the cell. inputs/process.csv has the same times

    def found(s):
        s.now_ = s.here = -1e9  # when something new began or ended, and when a person was here
        s.took = {}  # (list, chunk, leg) -> (s, does it end with a step for a person), timed on the motors before
        s.legs = {}  # (nr, chunk) -> [leg, since when, does it wait for a person now]
        s.told = None  # when words() looked for the next visit, and what it found
        s.cell.together, s.cell.calls = (
            True,
            s.calm,
        )  # a method and no lambda: a copy of the list has to ask its own clock
        s.port = False  # a finished stator lies in the port
        s.works = C.Counter()  # seconds that each unit worked
        # (nr, chunk) -> when it began. After a new start of the program a wait begins again, and so does its time here
        s.begun = {}
        s.cell.hot = s.hot
        for r in s.L:
            has = [m for m in s.cell.m.values() if m.job and (m.spec or {}).get('nr') == r['nr'] and not m.spec.get('home')]  # fmt: skip
            if r['state'] == 'waits' and has:
                r.update(state='runs', chunks=s.skipped(r))
            if r['state'] == 'runs':
                for m in has:
                    r['chunks'][str(m.spec['chunk'])] = 'runs'
                for k, v in r['chunks'].items():
                    m = s.cell.m[jobs.phases(s.cell.q, r['spec']['list'])[int(k)]['unit']]
                    if v == 'runs' and not (m.job and m.spec.get('nr') == r['nr'] and m.spec.get('chunk') == int(k)):
                        if not s.ended(m, r['nr'], int(k)):  # neither begun nor finished: must not happen
                            r['results'].append(dict(what=k, off=0.0, ok=False, why='the record has a gap: nobody knows whether every step of this motor was done'))  # fmt: skip
                        else:
                            r['results'] += m.ended['results']
                        r['chunks'][k] = 'done'  # its unit has finished it, only this list did not hear of it any more
                s.port = s.port or r.get('port', False)
        s.last = next((r['spec']['list'] for r in reversed(s.L) if r.get('chunks', {}).get('0') == 'done' and not r.get('care')), '')  # fmt: skip

    def skipped(s, r):
        """The chunks that this job leaves out: they count as done from the beginning."""
        L, mine = jobs.phases(s.cell.q, r['spec']['list']), jobs.parts_of(s.cell.q, r['spec'])
        return {str(i): 'done' for i in range(len(L)) if i not in mine}

    def places(s, r):
        L = sorted(q for q, nr in s.claims().items() if nr == r['nr'])
        hot = '. Heat gloves: what lies in press, coat or cool can have 200 °C' if {'press', 'coat', 'cool'} & {*L} else ''  # fmt: skip
        return ', '.join(L) + ' and the hand' + hot

    def claims(s, more=None, over=False):
        """Station -> motor that has a piece there. more: chunks that are counted as started, (nr, chunk). over: as it will be when everything that works now has ended."""
        out = {}
        for r in s.run():
            L, mine = jobs.phases(s.cell.q, r['spec']['list']), jobs.parts_of(s.cell.q, r['spec'])
            seen = [int(k) for k in r['chunks'] if int(k) in mine] + ([more[1]] if more and more[0] == r['nr'] else [])
            for i in sorted(seen):
                for q in L[i]['at']:
                    out[q] = r['nr']
                if L[i].get('full'):
                    j = next(j for j in range(i + 1, len(L)) if L[j]['unit'] == 'hand')
                    out |= {q: r['nr'] for q in L[j]['at'] if j not in seen}
                if over or r['chunks'].get(str(i)) == 'done':
                    for q in L[i]['free']:
                        if out.get(q) == r['nr'] and not any(
                            k > i and q in L[k]['at'] and q not in L[k]['free'] for k in seen
                        ):
                            out.pop(q, None)
        return out

    def safe(s, nr, i):
        """Can all motors on the way still be finished one after the other when this piece starts now? What works already has all its stations and ends by itself, so the moment after it counts."""
        held = s.claims((nr, i), over=True)
        left = {}
        for r in s.run():
            L = jobs.phases(s.cell.q, r['spec']['list'])
            left[r['nr']] = {
                q for k, c in enumerate(L) if str(k) not in r['chunks'] and (r['nr'], k) != (nr, i) for q in c['at']
            }
        while left:
            ok = next((n for n, need in left.items() if all(held.get(q, n) == n for q in need)), None)
            if ok is None:
                return False
            del left[ok]
            held = {q: n for q, n in held.items() if n != ok}
        return True

    def cooling(s, r):
        """(a stator of this motor lies on the block or is on its way there, the seconds that it has cooled there). What the hand has done counts, and not what the claims say."""
        L = jobs.phases(s.cell.q, r['spec']['list'])
        i = next((i for i, c in enumerate(L) if c['unit'] == 'cool'), None)
        if i is None:
            return False, 0.0
        moved = [r['chunks'].get(str(k)) for k, c in enumerate(L) if c['unit'] == 'hand' and 'cool' in c['at']]
        lies = moved[0] is not None and moved[1] != 'done'
        return lies, (s.now - s.begun.get((r['nr'], i), s.now)) / s.cell.m['cool'].short if r['chunks'].get(str(i)) else 0.0  # fmt: skip

    def times(s, r):
        """The numbers of this motor. If its own time on the block is too short the machine says so when that piece begins, and until then the time of its kind counts."""
        try:
            return jobs.params(s.cell.q, r['spec'])
        except ValueError:
            par = {k: v for k, v in r['spec']['par'].items() if k not in ('cool_s', 'hot_s')}
            return jobs.params(s.cell.q, r['spec'] | dict(par=par))

    def hot(s):
        """Does a stator from the oven stand on the block that is still too hot to touch? Then nobody is asked to open the cell."""
        for r in s.run():
            lies, t = s.cooling(r)
            if lies and 'cooled' not in r and t < s.times(r)['hot_s']:
                return True
        # that of a dropped job lies there until a person takes it out
        r = s.L[s.home['nr']] if s.home and not s.home['asked'] else None
        lies, t = s.cooling(r) if r else (False, 0.0)
        return lies and 0.0 < t < s.times(r)['hot_s']

    def stays(s, m):
        return s.must() is not None if m.unit == 'hand' else m.unit in s.claims()

    def touched(s):
        """Stations into which the hand reaches now."""
        h = s.cell.m['hand']
        return set(h.spec.get('near', ())) if h.job and h.spec else set()

    def calm(s):
        """Nothing began or ended in the last moment: so nothing else can go on."""
        return s.now - s.now_ > s.CALM

    def near(s):
        """Is somebody here, or can nothing else go on? Only then the hand goes to the port and waits there for a person, because the other stations need it too."""
        if s.now - s.here < s.STAYS:
            return True
        return s.cell.calls() and not s.cell.wanted and s.cell.quiet(s.cell.m['hand'])

    def ready(s, r, i, c, held):
        """May this piece of this motor start now?"""
        q, m = s.cell.q, s.cell.m[c['unit']]
        if (c['port'] or c['puts'] and s.port) and not s.near():
            return False
        if not s.free(m) or any(r['chunks'].get(str(k)) != 'done' for k in c['after']):
            return False
        L = jobs.phases(q, r['spec']['list'])
        need = set(c['at'])
        if c.get('full'):  # the hand will still hold the piece: the trip after it has to be possible too
            j = next(j for j in range(i + 1, len(L)) if L[j]['unit'] == 'hand')
            need |= L[j]['at']
            if any(r['chunks'].get(str(k)) != 'done' for k in L[j]['after'] if k < i):
                return False
        if any(held.get(p, r['nr']) != r['nr'] for p in need):
            return False
        hand = s.cell.m['hand']
        if c['unit'] == 'hand':
            must = s.must()
            if must and must != (r['nr'], i):
                return False
            at = jobs.pose(q, r['spec']['list'], c['a'])
            for p in c['at']:
                u = s.cell.m.get(p)
                if u and (u.job or any(cells.away(u, n, z, at[n]) for n, z in u.goal.items() if n in at)):
                    return False
        elif c['unit'] in s.touched() or hand.job and hand.spec and hand.spec.get('home'):
            return False
        if c['heats'] and s.early(r):
            return False
        return s.safe(r['nr'], i)

    def early(s, r):
        """Would this stator come out of the oven before the block is free on which it cools? Then it waits cold, because nothing may stay on the hot plate or in the oven for longer than it has to.
        The stators before it are bonded and cured while others cool, but the block takes them one after the other, and each stays there until the grinding table is free.
        """
        q, block, table = s.cell.q, 0.0, 0.0

        def left(r):
            """Seconds that this motor still needs on its hot way, on the block, and on the grinding table."""
            p, name = s.times(r), r['spec']['list']
            hot = dict(press=p['bond_s'], coat=p['cure_s'], cool=p['cool_s'], grind=p.get('grind_bore', 0) + p.get('grind_rotor', 0))  # fmt: skip
            for i, c in enumerate(jobs.phases(q, name)):
                if c['unit'] in hot and c['cooks']:
                    state = r['chunks'].get(str(i))
                    gone = s.now - s.begun.get((r['nr'], i), s.now) if state == 'runs' else 0.0
                    short = s.cell.m[c['unit']].short  # tests
                    hot[c['unit']] = 0.0 if state == 'done' else max(hot[c['unit']] * short - gone, 0.0)
            return hot['press'] + hot['coat'], hot['cool'], hot['grind']

        for other in s.run():
            if other['nr'] < r['nr']:
                a, b, c = left(other)
                block = max(max(block, a) + b, table)
                table = block + c
        return block > left(r)[0]

    def must(s):
        """The trip that has to come next, because the hand still holds the piece of the one before."""
        for r in s.run():
            L = jobs.phases(s.cell.q, r['spec']['list'])
            for i, c in enumerate(L):
                if c['next'] and str(i) not in r['chunks'] and any(L[k].get('full') and str(k) in r['chunks'] for k in c['after'] if L[k]['unit'] == 'hand' and k == max(k for k in c['after'] if L[k]['unit'] == 'hand')):  # fmt: skip
                    return r['nr'], i
        return None

    def timed(s, r, k, m, over=False):
        """Notes how long a unit works until it needs a person, and from there to its end."""
        leg = s.legs.setdefault((r['nr'], int(k)), [0, s.now, False])
        asks = not over and s.cell.asking(m)
        if over or asks and not leg[2]:
            if (
                m.unit != 'cut' or r['spec'].get('par', {}).get('only') != 'rotor'
            ):  # it cuts fewer sheets for a rotor alone
                s.took[r['spec']['list'], int(k), leg[0]] = s.now - leg[1], not over
            leg[2] = asks
        elif leg[2] and not asks:
            leg[:] = leg[0] + 1, s.now, False

    def coming(s):
        """When the cell will ask the next time, as far as the times of the motors before tell it: (s from now, minutes of work, the stations). None: it waits already, or a piece of work was not timed yet.
        It plays the pieces of work forward by the same rules, without the motors that have not begun."""
        q, R_ = s.cell.q, s.run()
        if s.cell.visit or not R_ or s.home:
            return None
        real, run, asks = (s.now, s.begun, [r['chunks'] for r in R_]), {}, []
        phases = {r['nr']: jobs.phases(q, r['spec']['list']) for r in R_}
        try:
            s.begun = dict(s.begun)
            for r in R_:
                r['chunks'] = dict(r['chunks'])
                for k in [k for k, v in r['chunks'].items() if v == 'runs']:
                    n, since, waits = s.legs.get((r['nr'], int(k)), (0, s.now, False))
                    if waits:
                        asks.append(phases[r['nr']][int(k)]['unit'])
                        continue
                    took = s.took.get((r['spec']['list'], int(k), n))
                    if took is None:
                        return None
                    run[r['nr'], int(k)] = max(since + took[0], s.now), took[1], r
            while True:
                for r in R_:
                    for i, c in enumerate(phases[r['nr']]):
                        busy = {phases[nr][k]['unit'] for nr, k in run} | {*asks}
                        if str(i) in r['chunks'] or c['unit'] in busy or c['port'] or not s.can(r, i, c):
                            continue
                        took = s.took.get((r['spec']['list'], i, 0))
                        if took is None:
                            return None
                        r['chunks'][str(i)], s.begun[r['nr'], i] = 'runs', s.now
                        run[r['nr'], i] = s.now + took[0], took[1], r
                rests = lambda nr, k: phases[nr][k]['unit'] == 'cut' or phases[nr][k]['unit'] == 'cool' and not s.hot()
                work = [t for (nr, k), (t, _, _) in run.items() if not rests(nr, k)]
                if not work and (asks or not run):
                    break
                (nr, k), (t, ends, r) = min(run.items(), key=lambda w: w[1][0])
                if s.hot() and t - s.now > 5.0:  # a stator gets cold enough before the next piece of work ends
                    t, nr = s.now + 5.0, None
                s.now = max(s.now, t)
                if nr is None:
                    continue
                del run[nr, k]
                if ends:
                    asks.append(phases[nr][k]['unit'])
                else:
                    r['chunks'][str(k)] = 'done'
            minutes = s.DOOR + sum(s.MINUTES.get(u, s.TASK) for u in asks)
            return (s.now - real[0], minutes, sorted(asks, key=cells.FIRST.index)) if asks else None
        finally:
            s.now, s.begun = real[:2]
            for r, chunks in zip(R_, real[2]):
                r['chunks'] = chunks

    def can(s, r, i, c):
        """ready() without the units: as far as the list alone knows it."""
        L, held = jobs.phases(s.cell.q, r['spec']['list']), s.claims()
        need = set(c['at'])
        if any(r['chunks'].get(str(k)) != 'done' for k in c['after']):
            return False
        if c.get('full'):
            need |= L[next(j for j in range(i + 1, len(L)) if L[j]['unit'] == 'hand')]['at']
        if any(held.get(p, r['nr']) != r['nr'] for p in need) or c['heats'] and s.early(r):
            return False
        must = s.must()
        return not (c['unit'] == 'hand' and must and must != (r['nr'], i)) and s.safe(r['nr'], i)

    def words(s):
        text = super().words()
        if (
            s.home and not s.home['asked'] and not s.said and s.hot()
        ):  # nobody may open the cell yet, and the page says why
            if s.cell.m['hand'].hold:
                return 'The hand holds a hot stator of another motor. Press Go on: it lays it on the block in front of the oven. When that one is cold enough to touch, the cell asks for the pieces of the dropped motor'
            return 'The stator on the block in front of the oven is too hot to touch. When it is cold enough, the cell asks for the pieces of the dropped motor'
        if s.said or not s.run():
            return text
        if not s.told or s.now - s.told[0] > 5.0:  # the screen asks more often than that
            s.told = s.now, s.coming()
        next_ = s.told[1]
        if next_ and next_[0] > 60.0:
            at = time.strftime('%H:%M', time.localtime(time.time() + next_[0]))
            text += f'. The next visit is at about {at} and takes about {next_[1]:.0f} minutes, for: ' + ', '.join(next_[2])  # fmt: skip
        return text

    def start(s, r, i, c):
        q, m = s.cell.q, s.cell.m[c['unit']]
        spec = part(q, r['spec'], c)
        A = q['units'][c['unit']]
        still = {n for n, a in A.items() if a.get('feed') or a.get('turns') == 'free'}
        go = {n: z for n, z in m.goal.items() if n not in still}
        if any(abs(z - spec['at'][n]) > A[n]['creep'] + 0.05 for n, z in go.items()):
            w = cells.ways(q, c['unit'], r['spec']['list'])
            here = w.snap({n: go[n] for n in w.names}, {n: A[n]['creep'] for n in w.names})
            way = w.route(here, {n: spec['at'][n] for n in w.names})
            if way is None:
                return f'no played way from where it stands to the start of row {c["a"] + 1}'
            spec |= dict(route=way, at={n: 0.0 if n in still else z for n, z in m.goal.items()})
        par = spec['par'] | dict(
            new_kind=i == 0 and s.last != r['spec']['list'] and not r.get('care'),  # a look needs no other tools
            port_full=c['puts'] and s.port,
        )
        got = {k['what']: k['high'] for k in r['results'] if 'high' in k}
        if 'high' in par and i == 0 and par['new_kind']:
            s.cell.thread(None)  # another motor has another strip
        if 'high' in par and c['unit'] == 'cut' and s.cell.coil:
            par['sheet'] = [[0, s.cell.coil]]
        if 'high' in par and c['unit'] in ('press', 'join'):
            if ('rotor sheets' if par.get('piece', '') == 'rotor stack' or par.get('only') else 'sheets') not in got:
                return 'nobody knows how high this stack is, because the thickness of its sheets was not typed: drop this job'
            if c['unit'] == 'join':
                high = got.get('stator stack', got['sheets'])
            else:
                high = got['sheets'] if par['piece'] == 'stator stack' else got['rotor sheets']
            par['tall'] = round(high - par['high'], 3)
        if c['unit'] == 'grind':
            par['cooled_s'] = r.get('cooled', 0.0)
        rows = q['lists'][r['spec']['list']][c['a'] : c['b']]
        if any(w[1] == 'cool' and w[4] == 'put' for w in rows):
            there = next((o for o in s.run() if o is not r and s.cooling(o)[0]), None)
            if there:
                return f"two stators for one place: the one of job {there['nr'] + 1} still lies on the block in front of the oven"
        spec |= dict(par=par, nr=r['nr'], chunk=i, near=sorted(c['at']) if c['unit'] == 'hand' else [])
        return s.begin(m, f"{r['nr']}.{i} {r['spec']['list']}", spec)

    def begins(s, units=None):
        """Each piece of work that can begin now begins, units: only at these stations. False: one cannot, and the list says why."""
        M, held = s.cell.m, s.claims()
        for r in s.run():
            for i, c in enumerate(jobs.phases(s.cell.q, r['spec']['list'])):
                if units and c['unit'] not in units or str(i) in r['chunks'] or not s.ready(r, i, c, held):
                    continue
                why = s.start(r, i, c)
                if why:
                    s.said = f"{M[c['unit']].name}: {why}"
                    s.going = False
                    return False
                s.said = ''
                r['chunks'][str(i)] = 'runs'
                s.begun[r['nr'], i] = s.now_ = s.now
                s.set(r, 'runs')
                held = s.claims()
        return True

    def tick(s, dt):
        s.now += dt
        q, M = s.cell.q, s.cell.m
        if s.cell.came:
            s.cell.came, s.here = False, s.now
        s.watch(M['hall'])
        for u, m in M.items():
            if m.state == 'RUN' and u != 'hall':
                s.works[u] += dt
        for r in s.run():
            r['seconds'] = round(r['seconds'] + dt, 3)
            L = jobs.phases(q, r['spec']['list'])
            for k, v in list(r['chunks'].items()):
                m = M[L[int(k)]['unit']]
                if v == 'runs':
                    s.begun.setdefault((r['nr'], int(k)), s.now)
                    s.timed(r, k, m)
                if v == 'runs' and m.job is None and not s.ended(m, r['nr'], int(k)):
                    if not any(q.state in ('RUN', 'STOPPING') for q in M.values() if q.job and q.unit != 'hall'):
                        s.off(r)
                    s.going = False
                    break
                if v == 'runs' and m.job is None and m.state == 'READY':
                    r['chunks'][k] = 'done'
                    s.now_ = s.now
                    s.timed(r, k, m, True)
                    r['results'] += m.results
                    if m.unit == 'cool':  # so long it has cooled: the wheel asks for it
                        r['cooled'] = round(s.cooling(r)[1] + dt / m.short, 1)
                    if k == '0' and not r.get(
                        'care'
                    ):  # the tools and the strip for this kind of motor are in the stations now
                        s.last = r['spec']['list']
                    if L[int(k)]['unit'] == 'hand' and 'port' in L[int(k)]['at']:
                        s.port = r['port'] = int(k) == max(jobs.parts_of(q, r['spec']))
                    s.set(r, 'runs')
            if len(r['chunks']) == len(L) and all(v == 'done' for v in r['chunks'].values()):
                bad = [w for w in r['results'] if not w['ok']]
                s.set(r, 'scrap' if bad else 'done', '; '.join(w['why'] for w in bad))
        hall = M['hall']
        busy = bool(s.run()) or s.going and s.next() is not None or bool(s.home)
        s.cell.over = not busy
        if busy and s.free(hall):
            s.begin(hall, 'air and suction', dict(list=q['played'][0], par={}))
        if s.home:
            s.cell.over = False
            if not s.cell.visit and s.cell.staying(hall):
                s.begins(
                    ('cool',)
                )  # the clock of a hot stator has to begin, or nobody could ever open the cell for the pieces of the dropped job
            return s.go_home()
        if s.cell.visit or not s.cell.staying(hall):
            return
        # a unit waits for a person: all others go on until nothing else can begin, and then the cell asks once for everything
        if not s.begins():
            return
        n, on = s.next(), s.run()
        if s.going and n and s.waits_for_look(n):
            return
        if s.going and n and len(on) < s.MOST and all(r['spec']['list'] == n['spec']['list'] for r in on):
            if on and '1' not in on[-1]['chunks']:
                return
            L = jobs.phases(q, n['spec']['list'])
            n['chunks'] = s.skipped(n)
            n['state'] = 'runs'
            if s.ready(n, 0, L[0], s.claims()) and not s.start(n, 0, L[0]):
                n['chunks']['0'] = 'runs'
                s.now_ = s.now
                s.set(n, 'runs')
            else:
                n['state'] = 'waits'

    def drop(s, nr=None):
        why = super().drop(nr)
        if not why:
            s.home['units'] = [
                'hand',
                *(u for u in s.cell.m if u not in ('hand', 'hall')),
            ]  # first the hand, so that no station moves round it
        return why
