"""The lists of moves for real parts in the gauge cell. They are too many for the repository: design/Gauge/src/jobs.py makes them once on the control computer.

python design/Gauge/src/jobs.py --lists   writes design/Gauge/lists/<list>.csv, with the columns of moves.csv and `feed` in mm/s where a tool cuts, and <list>.pieces.csv
python partlists.py [LIST]                then looks at all of them, once. Says which jobs of the gauge cell may run, and why not the others

Nobody has looked at these lists in this program. So one counts only if design/Gauge/data/proved.csv knows its sum, if the proof has found no fault, and if the
tables of the cell are still the ones of the proof. Then its steps have to have names that the rules in cells/steps.csv know, because a rule that finds no step says nothing.
"""

import collections as C, csv, hashlib, importlib.util, io, json, math, pathlib, sys

sys.dont_write_bytecode = True
H = pathlib.Path(__file__).resolve().parent
GAUGE = H.parent / 'Gauge'
FOLDER = GAUGE / 'lists'
PROOF = GAUGE / 'data/proved.csv'
MAKE = 'python design/Gauge/src/jobs.py --lists'
# steps of plan.py in design/Gauge/src that none of the played lists has
MORE = {
    ('cutter', 'down beside the edge'),
    ('probe', 'touches the lower side'),
    ('probe', 'touches the floor'),
    ('turner', 'back'),
}

NARROW = 'narrow jaws on'  # work for a person before the first move
CUTS = 'along the edge', 'down on the ring', 'down beside the edge', 'into the hole'

rows = lambda t: list(csv.DictReader(io.StringIO(t.removeprefix('\ufeff'))))


def sum_of(moves, pieces):
    """What proved.csv says about the text of the two files."""
    return hashlib.sha256(f'{moves}|{pieces}'.encode()).hexdigest()[:12]


def tables():
    """The sum over the tables and programs of the gauge cell as they are today. Its planner says over which ones. None: it does not say."""
    f = GAUGE / 'src/jobs.py'
    if not f.exists():
        return None
    spec = importlib.util.spec_from_file_location('gauge_jobs', f)
    m = importlib.util.module_from_spec(spec)
    old = list(sys.path)
    try:
        spec.loader.exec_module(m)
    finally:
        sys.path[:] = old  # it puts its own folder in front, where another cell.py lies
    return getattr(m, 'TABLES', None)


def looked(q):
    """Sum of all that turns a list into orders. A new version of it has to look at every list again."""
    t = [(H / f).read_bytes() for f in ('partlists.py', 'cells.py', 'jobs.py', 'lie.py')]
    return hashlib.sha256(b'|'.join([*t, json.dumps([q[k] for k in ('units', 'signals', 'values', 'rules', 'sizes', 'stand')]).encode()])).hexdigest()[:12]  # fmt: skip


class Lists(dict):
    """The lists of the gauge cell: the played ones, and those of real parts when a job needs one."""

    KEEP = 4  # so many of them stay in the memory

    def __init__(s, q, folder=None, proof=None, today=None):
        super().__init__(q['lists'])
        s.q, s.folder, s.today, s.last = q, pathlib.Path(folder or FOLDER), today, {}
        p = pathlib.Path(proof or PROOF)
        s.proof = {r['list']: r for r in rows(p.read_text(encoding='utf-8'))} if p.exists() else {}
        s.steps = {(r[1], r[2]) for L in q['lists'].values() for r in L} | MORE
        s.known()

    def known(s):
        """What look() has found, kept beside the lists."""
        p = s.folder / 'looked.json'
        has = json.loads(p.read_text(encoding='utf-8')) if p.is_file() else {}
        s.seen = has.get('lists', {}) if has.get('by') == looked(s.q) else {}

    def __contains__(s, n):
        return super().__contains__(n) or not s.why(n)

    def get(s, n, other=None):
        return s[n] if n in s else other

    def proved(s, n):
        """The line of the proof for this list, if it still holds."""
        if not n:
            raise ValueError('the planner of the gauge cell has no list for this part')
        r = s.proof.get(n)
        if r is None:
            raise ValueError('nobody has proved a list of moves for this part: python design/Gauge/src/jobs.py')
        if r['faults']:
            raise ValueError(f"the proof of its list has found a fault: {r['faults']}")
        s.today = s.today or tables() or 'unknown'
        if r.get('tables') != s.today:
            raise ValueError('the tables of the gauge cell have changed since its list was proved: python design/Gauge/src/jobs.py')  # fmt: skip
        return r

    def why(s, n):
        """'' or why this list must not run. Quick, because the page asks for more than a thousand jobs at once: the list itself is read when its job begins."""
        if super().__contains__(n):
            return ''
        try:
            r = s.proved(n)
        except ValueError as e:
            return str(e)
        L = s.seen.get(n)
        if L is None or L['sum'] != r['sum']:
            return (
                f'the control program has not looked at its list yet: {MAKE}, then python design/Control/partlists.py'
            )
        return L['why']

    def narrow(s, n):
        """Does somebody have to put the narrow jaws on for this list?"""
        return s.seen[n]['narrow'] if n in s.seen else any(r[2] == NARROW for r in s[n]) if n in s else False

    def __missing__(s, n):
        if n not in s.last:
            s.last = dict([*s.last.items(), (n, s.read(n))][-s.KEEP :])
        return s.last[n]

    def read(s, n):
        r = s.proved(n)
        f = [s.folder / f'{n}.csv', s.folder / f'{n}.pieces.csv']
        if not all(p.is_file() for p in f):
            raise ValueError(f'its list of moves is not on this computer: {MAKE}')
        t = [p.read_bytes().decode('utf-8', 'replace').replace('\r\n', '\n') for p in f]
        if sum_of(*t) != r['sum']:
            raise ValueError(f'its list of moves is not the one that was proved: {MAKE}')
        return s.moves(rows(t[0]))

    def look(s, say=lambda t: None):
        """Reads every proved list and turns it into orders once. What stops there would stop a part between the jaws later."""
        import cells

        old, out = s.seen, {}
        for i, (n, r) in enumerate(s.proof.items()):
            why, tight = '', False
            if old.get(n, {}).get('sum') == r['sum'] and (s.folder / f'{n}.csv').is_file():
                out[n] = old[n]
                continue
            try:
                tight = any(q[2] == NARROW for q in s[n])
                cells.make(s.q, 'Gauge', dict(list=n, par=dict(metal='steel' if n.endswith('s') else 'alu')))
            except (ValueError, KeyError, IndexError, TypeError) as e:
                why = str(e) if isinstance(e, ValueError) else f'its list cannot be read: {type(e).__name__} {e}'
            out[n] = dict(sum=r['sum'], why=why, narrow=tight)
            if i % 100 == 99:
                say(f'{i + 1} of {len(s.proof)} lists')
        s.seen = out
        s.folder.mkdir(parents=True, exist_ok=True)
        (s.folder / 'looked.json').write_text(json.dumps(dict(by=looked(s.q), lists=out)), encoding='utf-8')

    def moves(s, L):
        """The rows as the program needs them: [step, station, what, {axis: place}, act, piece, by, unit, None, what only this row says]."""
        A, T, cone = s.q['units']['Gauge'], s.q['sizes'], s.q['values']['cone_mm']
        out, at, low, sized = [], {}, False, {}
        for r in L:
            say = lambda t: ValueError(f"its list, step {r['step']} {r['what']}: {t}")  # noqa: B023
            if (r['station'], r['what']) not in s.steps:
                raise say('the program does not know what this step needs')
            to = {k: float(v) for k, v in (x.split('=') for x in r['to'].split(';') if x)}
            for k, lead in s.q['stand']['along'].items():
                if k in to and abs(to.pop(k) - to.get(lead, 9e9)) > 0.01:
                    raise say(f'{k} does not move together with {lead}')
            to = {f'Gauge/{k}': v for k, v in to.items()}
            for k, v in to.items():
                lo, hi = A[k]['limits'] if k in A else (1, 0)
                if not lo <= v <= hi:
                    raise say(f"{k[6:]} goes to {v:g}, and it may go from {lo:g} to {hi:g}" if k in A else f'there is no axis {k[6:]}')  # fmt: skip
            at |= to
            own = {k: float(r[k]) for k in ('feed', 'raised') if r[k]}
            if r['what'].startswith(CUTS) and not 0 < own.get('feed', 0) <= s.q['values']['feed_alu']:
                raise say(f"the cone would cut with {own.get('feed', 0):g} mm/s, and {s.q['values']['feed_alu']:g} is the most")  # fmt: skip
            low = r['what'] != 'jaws close' and (low or r['what'] == 'touches the lower side')
            if r['what'] == 'down beside the edge' and 'raised' not in own or not 0 <= own.get('raised', 0) < cone:
                raise say('nobody says how far the part stays over the ring')
            if own.get('raised') and not low:
                raise say(
                    'the arm sets the depth of this cut, and the ball has not touched the lower side in this grip'
                )
            if r['size']:
                if r['size'] not in T or not r['what'].startswith('touches'):
                    raise say(f"the inspection plan has no size {r['size']} for it")
                own |= dict(size=r['size'], drawn=0.0)
                sized.setdefault(r['size'], []).append((r['what'].split()[-1], dict(at), own))
            out.append([int(r['step']), r['station'], r['what'], to, r['act'], r['piece'], r['by'], 'Gauge', None, own])
        first = next((r[1:3] for r in out if r[2] != NARROW), None)
        if first != ['load', 'home'] or at.get('Gauge/Z') != 0.0 or out[-1][1] != 'load':
            raise ValueError('its list does not begin at home, or the arm does not end high up over a tray')
        for no, P in sized.items():
            s.drawn(no, T[no], P)
        return s.joined(out)

    def joined(s, L):
        """The pieces along an edge as one way. Round a corner there are hundreds of them, and the cone would stop and rub at the end of each."""
        A, names, out, at = s.q['units']['Gauge'], ['Gauge/X', 'Gauge/Y', 'Gauge/Z'], [], {}
        for r in L:
            old, at = [at.get(n, 0.0) for n in names], at | r[3]
            new = [at.get(n, 0.0) for n in names]
            if r[2] != 'along the edge' or not r[3].keys() <= set(names):
                out.append(r)
                continue
            if out[-1][2] != r[2] or not out[-1][8]:
                way = dict(names=names, points=[old], feeds=[], accel=0.9 * min(A[n]['a'] for n in names[:2]), follow=True)  # fmt: skip
                out.append([*r[:3], {}, *r[4:8], way, r[9]])
            if math.dist(old, new) > 1e-4:
                out[-1][8]['points'].append(new)
                out[-1][8]['feeds'].append(r[9]['feed'])
            out[-1][3] |= r[3]
        return [[*r[:8], None, r[9]] if r[8] and len(r[8]['points']) < 3 else r for r in out]

    def drawn(s, no, q, P):
        """Do these touches measure this line of the inspection plan? Each keeps the size that they would find on the drawing."""
        d, want = 0.0, {'hole'} if q['kind'] == 'bore' else {'side', 'floor'} if q['kind'] == 'depth' else {'side'}
        if {w for w, *_ in P} != want:
            raise ValueError(f"its list touches {', '.join(sorted({w for w, *_ in P}))} for the size {no}, {q['what']}")
        if q['kind'] == 'bore':
            xy = [(a['Gauge/X'], a['Gauge/Y']) for _, a, _ in P]
            ends = xy[0], max(xy, key=lambda p: math.dist(p, xy[0]))
            d = math.dist(*ends) + 2 * s.q['stand']['round']
            near = [min(range(2), key=lambda i: math.dist(p, ends[i])) for p in xy]
            if any(math.dist(p, ends[i]) > 0.01 for p, i in zip(xy, near)) or 2 * sum(near) != len(near):
                raise ValueError(f'its list does not touch the bore {no} on two opposite sides, equally often')
        if q['kind'] == 'depth':
            z = [sum(L) / len(L) for L in ([a['Gauge/Z'] for w, a, _ in P if w == k] for k in ('side', 'floor'))]
            d = z[0] - z[1]
        if q['kind'] != 'flat' and abs(d - q['size']) > 0.06:
            raise ValueError(
                f"its list measures {d:.2f} mm for the size {no}, {q['what']}: was the inspection plan changed?"
            )
        for *_, own in P:
            own['drawn'] = round(d, 4)


def main():
    import cells, shop

    q = cells.load('Gauge')
    q['lists'].look(print)
    n = C.Counter()
    for name, key, par, *_ in q['work']:
        if not sys.argv[1:] or key in sys.argv[1:]:
            why = shop.fits(q, dict(list=key, par=par))
            n[why] += 1
            if sys.argv[1:]:
                print(f"{name}, {par.get('part', '')}: {why or 'may run'}")
    print(
        f"{n.pop('', 0)} jobs may run, {sum(n.values())} not", *(f'{k} x {w}' for w, k in n.most_common()), sep='\n   '
    )


if __name__ == '__main__':
    main()
