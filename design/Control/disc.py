"""Which cutter stands in which place of the tool disc of a mill, and what a person has to change there.

The disc holds 16 cutters. The mill cell has 32 kinds of them, the long mill 37. design/Mill/src/plan.py sorts the work into a few fillings of the disc, and pallets with
the same filling follow each other. When a pallet needs a cutter that is not there, a person brings the whole filling at once.
The same visit takes out the cutters that would wear out before the job ends. What stands where, and how much each cutter has worked, stays in the records of the unit.

python disc.py           counts what a person changes for the pallets of the first line. Writes design/Mill/data/changes.csv and cutters_used.csv
python disc.py --check   says whether these files are old
python disc.py --test    plants mistakes in the count, each has to be noticed
"""

import collections as C, csv, io, math, pathlib, sys

FULL = 16  # places
JOB = 3  # pallets that a person brings at once
PROBE = 'P'
SIZED = (
    'R',
    'B',
)  # reamer and boring head have a size in their name: R5 is the reamer of 5 mm, B28 the boring head set to 28 mm
OPEN = dict(  # where the hand reaches the disc. The disc turns by hand while a hatch is open, and looks for its home afterwards
    Mill='Open the chip hatch',
    LongMill='The bridge stands at the back now: open the hatch in the back wall',
)


def kind(c):
    """The name of a cutter in design/Mill/inputs/cutters.csv."""
    return c[0] if c[0] in SIZED else c


def visits(programs):
    """In which order the cutters work on a pallet: [(name of the cutter, [(program, block), ...]), ...]. programs: for each the blocks as (name, blocks that come before).
    A cutter comes as late as its first program wants it and stays as long as it finds work, so a pallet needs few changes. One that comes too early would meet metal that another has to take first.
    """
    left = {
        (i, k): (name, {(i, j) for j in after}) for i, L in enumerate(programs) for k, (name, after) in enumerate(L)
    }
    out = []
    while left:
        ready = {}
        for key, (name, _) in sorted(left.items()):
            mine = ready.setdefault(name, [])
            if not any(j in left and j not in mine for j in left[key][1]):
                mine.append(key)
        all_ = {name: sum(n == name for n, _ in left.values()) for name in ready}
        best = max(ready, key=lambda n: (len(ready[n]) == all_[n], len(ready[n]) / all_[n], [-ord(c) for c in n]))
        if not ready[best]:
            raise ValueError('two programs wait for each other')  # cannot be: each one has a first block
        out.append((best, ready[best]))
        for key in ready[best]:
            del left[key]
    return out


def blocks(text):
    """The blocks of a program as design/Mill/data/room.csv writes them: [(name of the cutter, numbers of those that come before)]."""
    return [(n, {int(j) for j in after.split(',') if j}) for n, _, after in (q.partition('<') for q in text.split())]


def stages(one):
    """A pallet in parts between which a person sets the boring head to another size. Most have one part. Each is a pallet with its own cutters in the order in which they work."""
    out, head, seen = [[]], None, set()
    for c in one.get('order') or one['cutters']:
        if kind(c) == 'B':
            if head not in (None, c):
                out.append([])
            head = c
        out[-1].append(c)
    parts = []
    for L in out:  # what a cutter works on this pallet counts once
        own = {c: s for c, s in one.get('secs', {}).items() if c in L and c not in seen}
        seen |= set(L)
        parts.append(one | dict(name=one['name'] + (f'/{len(parts) + 1}' if parts else ''), cutters=list(dict.fromkeys(L)), order=L, secs=own))  # fmt: skip
    return parts


def use(one, c, life):
    """Which share of its life a cutter loses on this pallet."""
    return one.get('secs', {}).get(c, 0.0) / 3600 / life


def often(q):
    """How many pallets of the line want each cutter."""
    if 'often' not in q:
        q['often'] = C.Counter(c for w in q['work'] for c in w[2].get('cutters', ()))
    return q['often']


def fill(pallets, has=None, worn=None, life=20.0, rare=None):
    """What stands in the disc for one pallet after the other: [(cutter -> place from 1, changes, the whole disc)].
    A change is (place, what goes out, what comes in, whether that has to be a new one).

    pallets: cutters of each, and if known its filling and the seconds that each cutter works. has: the disc now. worn: cutter -> share of its life that is gone.
    life: hours. rare: how often the line wants each cutter. What is in its place stays there.
    """
    at, worn, rare, out = list(has or [''] * FULL), dict(worn or {}), rare or {}, []
    for i, one in enumerate(pallets):
        S, rest = list(dict.fromkeys(one['cutters'])), pallets[i:]
        if len(S) > FULL:
            raise ValueError(f'{len(S)} cutters are needed and the disc holds {FULL}')
        later = list(dict.fromkeys(c for q in rest for c in q['cutters']))
        ends = lambda c, L: worn.get(c, 0.0) > 0 and worn[c] + sum(use(q, c, life) for q in L if c in q['cutters']) > 1
        new = []
        # at the beginning of a job somebody stands there anyway
        if any(c not in at or ends(c, [one]) for c in S) or not i and any(c not in at or ends(c, rest) for c in later):
            # a filling does not know the sizes of reamer and boring head, and there is one head
            rest_ = [c for c in (*one.get('filling', ()), *later) if c not in SIZED and not (kind(c) == 'B' and any(kind(s) == 'B' for s in S))]  # fmt: skip
            head = next((c for c in rest_ if kind(c) == 'B'), None)
            rest_ = [c for c in rest_ if kind(c) != 'B' or c == head]
            want = list(dict.fromkeys([*S, *rest_, *([PROBE] if 'filling' in one else [])]))[:FULL]
            for c in want:
                fresh = ends(c, rest)
                if c in at:
                    if fresh:
                        new.append((at.index(c) + 1, c, c, True))
                else:
                    old = [k for k in range(FULL) if kind(c) == 'B' and at[k] and kind(at[k]) == 'B']
                    # the last place is that of the probe: there is its cover, and no cutter needs to go out for it
                    old = old or [k for k in range(FULL) if at[k] not in want and (k == FULL - 1) == (c == PROBE)]
                    k = max(old or (k for k in range(FULL) if at[k] not in want), key=lambda k: (not at[k], -rare.get(at[k], 0), -k))  # fmt: skip
                    new.append((k + 1, at[k], c, fresh))
                    at[k] = c
                if fresh:
                    worn[c] = 0.0
        for c in S:
            worn[c] = worn.get(c, 0.0) + use(one, c, life)
        out.append(({c: at.index(c) + 1 for c in S}, sorted(new), at[:]))
    return out


def say(cell, new, known):
    """What the person reads."""
    t = ', '.join(f'place {k}: {c}' + (' new, the old one is worn' if a == c else ' new' * f + (f' in place of {a}' if a else '')) for k, a, c, f in new)  # fmt: skip
    rest = '' if known else ' Nobody knows what stands there now: whatever is in one of these places goes out.'
    # in the long mill somebody stands at the hatch while the bridge is there, and the setter is at the other end: there each new one is measured at its first use
    stay = '. Then stay until the cell has measured the new ones' if cell == 'Mill' else ''
    return f'{OPEN[cell]} and change these cutters in the disc. {t}.{rest} The numbers stand on the disc and on the holders{stay}'


# --- the count for the first line ---
D = pathlib.Path(__file__).resolve().parents[1] / 'Mill'


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def load():
    """Pallets in the order of the plan with the order of their cutters and the seconds of each, and the numbers of the tables."""
    secs, own = {}, {r['program']: blocks(r['blocks']) for r in table(D / 'data/room.csv')}
    for r in table(D / 'data/work.csv'):
        secs[r['program']] = [(c, float(s)) for c, s in (q.split(':') for q in r['cutters'].split())]
    full = {r['disc']: r['cutters'].split() for r in table(D / 'data/fillings.csv')}
    L = []
    for r in table(D / 'data/pallets.csv'):
        t, P = C.Counter(), [p.partition('@')[0] for p in r['programs'].split('|')]
        for p in P:
            for c, s in secs[p]:
                names = {n for n, _ in own[p] if kind(n) == c}
                for n in names:  # two sizes in one program share the seconds
                    t[n] += s / len(names)
        order = [PROBE, *(c for c, _ in visits([own[p] for p in P]))]  # it finds the blanks before anything cuts
        L.append(dict(name=r['pallet'], job=int(r['job']), metal=r['metal'], disc=r['disc'], cutters=list(dict.fromkeys(order)), order=order, filling=full[r['disc']], tall=int(r['empty_above']), secs=t))  # fmt: skip
    V = {r['name']: float(r['value']) for r in table(D / 'inputs/process.csv')}
    more = {r['item']: float(r['pieces']) for r in table(D / 'inputs/more.csv')}
    return L, V, dict(holders=int(more['tool holder ISO 20 ER16']), usd={r['id']: float(r['usd']) for r in table(D / 'inputs/cutters.csv')})  # fmt: skip


def in_jobs(L):
    """Three pallets with one metal and one filling belong together. One with high blanks lies on the top shelf, so it is the first of them.
    The plan says which: a person turns pieces over between two jobs, so nobody may bring a pallet with one of them earlier.
    """
    out = []
    for one in L:
        last = out[-1] if out else []
        if (
            len(last) in (0, JOB)
            or one['tall']
            or any(last[0].get(k) != one.get(k) for k in ('metal', 'filling', 'job'))
        ):
            out.append([])
        out[-1].append(one)
    return out


def life(V, metal):
    return V['wear_h_steel' if metal == 'steel' else 'wear_h_soft']


def count(L, V, holders):
    """Plays all jobs. For each visit with a change: which cutters, how many a person has to clamp into a holder, and the minutes."""
    visits, has, worn, mounted, rare = [], None, {}, [], C.Counter(c for one in L for c in one['cutters'])
    J = in_jobs(L)
    for n, job in enumerate(J):
        h = life(V, job[0]['metal'])
        job = [s for one in job for s in stages(one)]
        for one, (_, new, now) in zip(job, fill(job, has, worn, h, rare)):
            has = now
            for _, _, c, fresh in new:
                if fresh:
                    worn[c] = 0.0
            if new:
                # what comes in must sit in a holder. Those that do not stand in the disc before are filled at the bench while the cell works
                before = len(visits)
                spare = [c for c in mounted if c not in [a for _, a, _, _ in new]]
                want = [c for _, _, c, f in new if f or c not in mounted]
                free = holders - FULL if before else holders
                coming = [c for *_, c, f in new if not f and c in mounted]
                early = max(0, min(len(want), free - len(coming)))
                later = [c for q in J[n + 1 :] for p in q for c in p['cutters']]
                next_ = {c: i for i, c in reversed(list(enumerate(dict.fromkeys(later))))}
                out = [a for _, a, c, f in new if a and a != c] + [c for c in spare if c not in now]
                keep = sorted(dict.fromkeys(out), key=lambda c: next_.get(c, 99))[: holders - FULL]
                mounted = [c for c in now if c] + keep
                visits.append(
                    dict(
                        visit=before + 1,
                        before_pallet=one['name'],
                        disc=one['disc'],
                        metal=one['metal'],
                        within_job=int(one is not job[0]),
                        cutters=len(new),
                        worn=sum(f for *_, f in new),
                        clamped_before=early,
                        clamped_then=len(want) - early,
                        person_min=round(V['disc_open_min'] + len(new) * V['disc_each_min'] + len(want) * V['holder_min'] + len(new) * V['measure_s'] / 60, 1),  # fmt: skip
                        cell_min=round(V['disc_open_min'] + len(new) * V['disc_each_min'] + (len(want) - early) * V['holder_min'] + len(new) * V['measure_s'] / 60, 1),  # fmt: skip
                        changes=' '.join(f'{k}:{c}{"*" * f}' for k, _, c, f in new),
                    )
                )
            for c in one['cutters']:
                worn[c] = worn.get(c, 0.0) + use(one, c, h)
    return visits


def used(L, V, more, visits):
    """How long each kind works and how many pieces of it the line wears out."""
    out = []
    new = C.Counter(q.split(':')[1].rstrip('*') for r in visits for q in r['changes'].split() if q.endswith('*'))
    for c, usd in more['usd'].items():
        h = {m: sum(s for one in L if one['metal'] == m for n, s in one['secs'].items() if kind(n) == c) / 3600 for m in ('soft', 'steel')}  # fmt: skip
        gone = sum(h[m] / life(V, m) for m in h)
        # a reamer for each size, and one boring head for all
        sizes = {n for one in L for n in one['cutters'] if kind(n) == c}
        pieces = max(1, len(sizes) if c == 'R' else 1) + sum(v for n, v in new.items() if kind(n) == c)
        out.append(dict(cutter=c, hours_soft=round(h['soft'], 2), hours_steel=round(h['steel'], 2), lives=round(gone, 2), pieces=pieces, usd=usd, sum_usd=round(pieces * usd, 2)))  # fmt: skip
    return out


def text(rows):
    b = io.StringIO()
    w = csv.DictWriter(b, list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return b.getvalue()


def wrong(L, V, visits, kinds):
    """Reads the count again and looks whether each pallet finds its cutters in the disc, sharp enough."""
    out, at, gone = [], [''] * FULL, {}
    by = {r['before_pallet']: r for r in visits}
    for one in [s for one in L for s in stages(one)]:
        r = by.pop(one['name'], None)
        for q in r['changes'].split() if r else ():
            k, c = q.rstrip('*').split(':')
            at[int(k) - 1] = c
            if q.endswith('*'):
                gone[c] = 0.0
        if len({c for c in at if c}) != sum(map(bool, at)):
            out.append(f"pallet {one['name']}: a cutter stands twice in the disc")
        if sum(kind(c) == 'B' for c in at if c) > 1:
            out.append(f"pallet {one['name']}: the boring head stands twice in the disc")
        for c in one['cutters']:
            if c not in at:
                out.append(f"pallet {one['name']}: {c} is not in the disc")
            was = gone.get(c, 0.0)
            gone[c] = was + use(one, c, life(V, one['metal']))
            if was and gone[c] > 1.0001:
                out.append(f"pallet {one['name']}: {c} works {gone[c]:.2f} times as long as it lasts")
    for r in kinds:
        if r['pieces'] < math.ceil(r['lives'] - 1e-6):
            out.append(f"{r['cutter']}: {r['pieces']} pieces for {r['lives']} lives")
    for job in in_jobs(L):
        out += [f"pallet {one['name']}: high blanks, and another pallet above it" for one in job[1:] if one['tall']]
    late = sum(r['within_job'] for r in visits)
    if late > len(visits) / 4:
        out.append(f'{late} of {len(visits)} times somebody has to come in the middle of a job')
    if len(visits) > MOST:
        out.append(f'{len(visits)} times somebody changes cutters, more than {MOST}')
    return out


MOST = 80  # changes in a line. Before the fillings there were 212. The sizes of reamer and boring head count since finding F214


def test():
    L, V, more = load()
    visits = count(L, V, more['holders'])
    kinds = used(L, V, more, visits)
    miss, n = [], 0

    def plant(name, words, L_=L, V_=V, visits_=visits, kinds_=kinds):
        nonlocal n
        n += 1
        said = wrong(L_, V_, visits_, kinds_)
        any(words in s for s in said) or miss.append(f'{name}: {said[:2] or "not noticed"}')

    copy = lambda rows: [dict(r) for r in rows]
    v = copy(visits)
    r = next(r for r in v[1:] if r['cutters'] > 5)
    r['changes'] = ' '.join(q for q in r['changes'].split() if q.endswith('*'))
    plant('a cutter that nobody was told to bring', 'is not in the disc', visits_=v)
    v = copy(visits)
    for r in v:
        r['changes'] = r['changes'].replace('*', '')
    plant('nobody is told that a cutter is worn', 'as long as it lasts', visits_=v)
    v = copy(visits)
    a = v[0]['changes'].split()
    v[0]['changes'] = ' '.join([a[0], a[1].split(':')[0] + ':' + a[0].split(':')[1], *a[2:]])
    plant('a cutter in two places', 'stands twice', visits_=v)
    k = copy(kinds)
    next(r for r in k if r['cutter'] == 'H10')['pieces'] = 2
    plant('too few cutters are bought', 'pieces for', kinds_=k)
    loose = [one | dict(disc=str(i), filling=one['cutters']) for i, one in enumerate(L)]
    plant('each pallet has a filling of its own', 'more than', visits_=count(loose, V, more['holders']))
    print(*miss, sep='\n') if miss else None
    print(f'disc.py: {n} planted mistakes, {len(miss)} not noticed')
    return 1 if miss else 0


def main():
    if '--test' in sys.argv:
        return test()
    L, V, more = load()
    visits = count(L, V, more['holders'])
    kinds = used(L, V, more, visits)
    bad = wrong(L, V, visits, kinds)
    for name, rows in (('changes.csv', visits), ('cutters_used.csv', kinds)):
        p = D / 'data' / name
        if '--check' in sys.argv:
            if not p.exists() or p.read_text(encoding='utf-8') != text(rows):
                bad.append(f'Mill/data/{name} is old: python design/Control/disc.py')
        else:
            p.write_text(text(rows), encoding='utf-8', newline='\n')
    print(*bad, sep='\n') if bad else None
    total = lambda R, k: sum(r[k] for r in R)
    print(
        f"disc.py: {len(L)} pallets in {len(in_jobs(L))} jobs, {len(visits)} times somebody changes cutters, {total(visits, 'within_job')} of them in the middle of a job. "
        f"{total(visits, 'cutters')} cutters, {total(visits, 'worn')} of them because the old one is worn. {total(visits, 'person_min') / 60:.1f} h of a person, the cell waits {total(visits, 'cell_min') / 60:.1f} h, {len(bad)} wrong"
    )
    if '--more' in sys.argv:
        for h in (*range(FULL, FULL + 6), *range(FULL + 6, 34, 2)):
            v = count(L, V, h)
            print(f"{h} holders: {total(v, 'person_min') / 60:.1f} h of a person, the cell waits {total(v, 'cell_min') / 60:.1f} h, {total(v, 'clamped_before') + total(v, 'clamped_then')} cutters clamped")  # fmt: skip
        print(f"cutters: {total(kinds, 'pieces')} pieces, US${total(kinds, 'sum_usd'):.0f}. The order list takes them from data/cutters_used.csv")  # fmt: skip
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
