"""What the page (screen.py) shows of a cell and what its buttons do: state, the job on the way, the next thing for a person, the list of work with its counts.

A cell has several units, for example the hand, the press and the winder of the motor cell. The page shows one state for all of them: the one that needs a person most.
A button here never opens a hatch and never switches power on: that is done at the cell, by its wired buttons.
"""

import math, collections as C

ORDER = (  # the first one that fits any unit is the state of the cell
    'fault',
    'waiting for a person',
    'waiting for its neighbour',
    'stopped',
    'off',
    'stopping',
    'recovery after a stop',
    'homing',
    'start checks',
    'running',
    'ready',
)
ACTS = (
    'cell reset',
    'cell start',
    'cell stop',
    'cell go on',
    'cell seen',
    'cell drop',
    'cell done',
    'cell strip',
    'list go',
    'list pause',
    'list again',
    'list skip',
    'list good',
    'list scrap',
    'care yes',
    'care no',
)


class Panel:
    def __init__(s, cell, shop, nc=None):
        """nc: the folder of the milling programs, from site.json. The page cannot change it."""
        s.cell, s.S, s.nc = cell, shop, nc

    # --- what a person sees ---
    def view(s):
        U = [(m, *m.words()) for m in s.cell.m.values()]
        word = min((w for _, w, _ in U), key=lambda w: ORDER.index(w) if w in ORDER else 99)
        L = s.S.L
        row = lambda r: dict(nr=r['nr'], name=r['name'], why=r['why'])
        say = list(dict.fromkeys(t for _, w, t in U if w == word and t))
        if word in ('ready', 'running') and not s.S.going and s.S.next():
            say.append('Press Go to start the list')
        last = [r for r in L if r['state'] in ('done', 'scrap')][-3:]
        why = C.Counter(r['why'] for r in L if r['state'] == 'refused')
        return dict(
            state=word,
            say=say,
            needs=word in ORDER[:3]
            or bool(s.S.said)
            or bool((s.S.care.stops() or s.S.air and s.S.air.blocked()) and s.S.next())
            or any(r['state'] == 'look' for r in L),
            units=[dict(name=m.unit, state=w, say=t, job=(m.job or '').split(' ', 1)[-1]) for m, w, t in U],
            list=s.S.count(),
            going=s.S.going,
            strip=dict(mm=s.cell.coil) if s.cell.q.get('coil') else None,
            types=any(m.number for m in s.cell.m.values()),
            now=[row(r) for r in s.S.run()],
            said=s.S.words(),
            next=[row(r) for r in L if r['state'] == 'waits'][:3],
            look=[row(r) for r in L if r['state'] == 'look'],
            last=[row(r) | dict(state=r['state'], minutes=round(r['seconds'] / 60, 1)) for r in last],
            refused=[dict(why=w, count=n) for w, n in why.most_common(3)],
            care=s.S.care.view(),
        )

    # --- what a person asks for ---
    def may(s, a, x):
        """'' or why this order is not taken."""
        if a not in ACTS:
            return 'no such order'
        if a in ('care yes', 'care no'):
            return s.S.care.may(x)
        if a in ('list again', 'list skip', 'list good', 'list scrap'):
            if not isinstance(x, int) or isinstance(x, bool) or not 0 <= x < len(s.S.L):
                return 'no such job on the list'
            state = s.S.L[x]['state']
            fits = {'list skip': ('waits',), 'list again': ('scrap', 'done', 'look', 'skipped')}.get(a, ('look',))
            return '' if state in fits else f'this job is on the list as: {state}'
        if a == 'cell done' and x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)):  # fmt: skip
            return 'a size is a number in mm'
        if a == 'cell drop':
            if not s.S.run():
                return 'nothing to drop'
            if x is not None and x not in [r['nr'] for r in s.S.run()]:
                return 'this job is not on the way'
            if any(m.state in ('RUN', 'STOPPING') for m in s.cell.m.values() if m.job):
                return 'press Stop first'
        return ''

    def do(s, a, x=None):
        M = list(s.cell.m.values())
        why = s.may(a, x)
        if why:
            return why
        if a == 'cell reset':
            for m in M:
                m.reset = m.state in ('SAFE_OFF', 'FAULT', 'NEED_PERSON')
        elif a == 'cell start':
            for m in M:
                m.start = m.state == 'STANDBY'
        elif a == 'cell stop':
            s.S.going = False
            for m in M:
                m.stop = True
        elif a == 'cell go on':
            why = [m.go_on() for m in M if m.hold]
            for m in M:
                m.start = m.state == 'STANDBY' and not m.hold
            s.S.going = True
            return next((w for w in why if w), '')
        elif a == 'cell seen':
            return next((w for w in [m.seen(n) for m in M for n in list(m.check)] if w), '')
        elif a == 'cell drop':
            s.S.going = False
            return s.S.drop(x)
        elif a == 'cell done':
            return s.cell.done(x)
        elif a == 'cell strip':
            s.cell.thread(None)
        elif a in ('list go', 'list pause'):
            s.S.going = a == 'list go'
        elif a in ('care yes', 'care no'):
            return s.S.care.answer(x, a == 'care yes')
        elif a == 'list again':
            return s.S.again(x)
        elif a == 'list skip':
            s.S.skip(x)
        else:
            s.S.finished(x, a == 'list good')
        return ''
