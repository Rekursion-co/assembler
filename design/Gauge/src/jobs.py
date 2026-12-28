"""What the gauge cell can do for every made part of the line. Writes data/jobs.csv and data/proved.csv.

python design/Gauge/src/jobs.py [--procs 2] [--every 97] [--fresh] [--no-proof] [--check] [--play]. Every different part gets its list of moves from plan.py, and
proof.py replays the list over the true shape. That is some hours of one processor for the whole line. What was found is kept outside the project
under the content of the shape, the tables of the cell and the programs, so a second run only repeats what has changed. --every takes each n-th list
by name, a sample that nobody has chosen, --fresh forgets what was kept. --check says whether the saved tables are those of today, without proving
again. The hardest lists are saved in data/worst_moves.csv and data/worst_pieces.csv, and --play sends them through design/src/cellclash.py too.

takes: yes if the cell breaks all edges but a few millimetres and measures all sizes that the inspection plan asks for. partly if something stays for a person.
"""

import collections as C
import concurrent.futures as cf
import csv
import hashlib
import json
import pathlib
import sys
import tempfile
import time
import traceback

sys.dont_write_bytecode = True
HOME = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME / 'src'))  # every cell has a file cell.py, and this one has to come first
JOBS, PROVED = HOME / 'data/jobs.csv', HOME / 'data/proved.csv'
WORST = {'data/moves.csv': 'data/worst_moves.csv', 'data/pieces.csv': 'data/worst_pieces.csv'}
FEW, SHARE = 3.0, 0.01  # mm and share of the edges that may stay without calling the part partly done. Assumption
KEEP = pathlib.Path(tempfile.gettempdir()) / 'assembler_gauge_jobs'
OWN = (
    'src/plan.py',
    'src/posed.py',
    'src/cell.py',
    'inputs/process.csv',
    'data/shapes.csv',
    'data/parts.csv',
    'data/axes.csv',
    'data/around.csv',
)
TESTS = 'src/proof.py', 'data/loops.csv'


def keep_in(folder):
    global KEEP
    KEEP = folder


def text(paths):
    return ''.join((HOME / p).read_text(encoding='utf-8-sig') for p in paths if (HOME / p).exists())


def digest(*parts):
    return hashlib.sha256('|'.join(parts).encode()).hexdigest()[:24]


CODE = digest(text(OWN))
# the planted faults at the end of proof.py do not change what a proof says
TEST = digest(*(q.split('\ndef put(')[0] for q in (text(TESTS[:1]), text(TESTS[1:]), (HOME.parent / 'src/cellclash.py').read_text(encoding='utf8').split('\ndef test(')[0])))  # fmt: skip
sys.path.insert(1, str(HOME.parent / 'src'))
STAGE = None


def planned(key):
    """The plan of one list in numbers. Kept by its content."""
    import plan
    import shapes

    form = plan.tables()[1][key[:-1]]
    sizes = plan.all_sizes(key)
    p = KEEP / f'{digest("plan", CODE, key, json.dumps(form), repr([q.key for q in sizes]))}.json'
    if p.exists():
        return json.loads(p.read_text(encoding='utf8'))
    metal = dict(a='aluminium', s='steel')[key[-1]]
    began = time.process_time()
    try:
        q = plan.best(key, shapes.body_of(form), metal, sizes)
    except plan.No as e:
        out = dict(key=key, why=str(e))
    except Exception:
        # not kept: a full memory is no fault of the list
        return dict(key=key, why='FAULT ' + traceback.format_exc().splitlines()[-1], cpu=0)
    else:
        side = q.A.rims()
        up = sum(c[3] - c[2] for c in q.corners)
        out = dict(key=key, why='', lies=q.lies, metal=metal, size=[round(float(v), 2) for v in q.A.size], kg=round(q.A.kg(), 3), edges=round(float(q.total), 1),
                   cone=round(float(q.reached['edges']), 1), brush=round(float(q.reached['corners']), 1), rims=round(side, 1), upright=round(float(up), 1),
                   under=round(float(sum(e.length for _, e in q.left)), 1), note='; '.join(q.why), sizes=[list(v.key) for v in q.done_sizes],
                   s=round(q.p.time, 1), touches=q.p.touches, holes=len(q.felt), regrips=q.regrips, rows=q.p.rows, pieces=q.p.sizes)  # fmt: skip
    out['cpu'] = round(time.process_time() - began, 1)
    p.write_text(json.dumps(out), encoding='utf8')
    return out


def numbers(r):
    """What the proof has seen, as numbers that can be kept."""
    return dict(places=r.places, edges=round(float(r.total), 1), cone=round(float(r.done), 1), brush=round(float(r.brushed), 1), narrow=round(float(r.narrow), 2), wide=round(float(r.wide), 2), friction=round(float(getattr(r, 'safe', 0)), 1), across=[[float(k), v] for k, v in r.wide_as.items()], down=[[float(k), v] for k, v in r.high_as.items()], bad=r.bad)  # fmt: skip


def proved(key, q):
    """The proof of one list in numbers. Kept by the content of the list and of the proof."""
    global STAGE
    import plan
    import proof

    form = plan.tables()[1][key[:-1]]
    sum_ = digest(json.dumps(q['rows']), json.dumps(q['pieces']))
    p = KEEP / f'{digest("proof 2", TEST, text(OWN[2:]), sum_, json.dumps(form))}.json'
    if p.exists():
        return json.loads(p.read_text(encoding='utf8'))
    STAGE = STAGE or proof.Stage()
    began = time.process_time()
    try:
        out = numbers(proof.Replay(STAGE, q['rows'], q['pieces'], proof.Solid(form), q['lies'], q['metal']))
    except Exception:
        return dict(bad=['FAULT ' + traceback.format_exc().splitlines()[-1]], places=0, sum=sum_[:12], cpu=0)
    out |= dict(sum=sum_[:12], cpu=round(time.process_time() - began, 1))
    p.write_text(json.dumps(out), encoding='utf8')
    return out


def claims(q, r):
    """Is less done than the plan says?"""
    if 'edges' not in r:
        return []
    bad, slack = [], 1.5 + 0.01 * q['edges']
    left = q['edges'] - q['cone'] - q['brush'], r['edges'] - r['cone'] - r['brush']
    if left[1] > left[0] + slack:
        bad.append(f'4 the plan leaves {left[0]:.0f} mm of the edges, but {left[1]:.0f} are not broken')
    if r['edges'] > q['edges'] + 4 + slack:
        bad.append(f'4 the plan knows {q["edges"]:.0f} mm of edges, there are {r["edges"]:.0f}')
    for kind, _, size, *_ in q['sizes']:
        see, off, two = dict(bore=(r['across'], 0.11, 1), depth=(r['down'], 0.2, 2), flat=(r['down'], 0.01, 1))[kind]
        got = two * max((v for k, v in see if abs(k - (0.0 if kind == 'flat' else float(size))) < off), default=0)
        if got < 8:
            bad.append(f'5 the plan counts the {kind} {size}, but it has only {got} touches')
    return bad


def one(job):
    key, proof = job
    q = planned(key)
    r = proved(key, q) if proof and not q['why'] else None
    if r:
        r['bad'] = r['bad'] + claims(q, r)
    return key, q, r


def by_hand():
    """Seconds that people spend on the edges and on the look at each job in the plan of the line, the jobs of each part, and the seconds of
    a part that the plan knows only as one of its small added parts."""
    sys.path.insert(0, str(HOME.parent / 'src'))
    import schedule

    D = schedule.data()
    h = schedule.run(D, schedule.alt(), log='by hand')
    own, jobs = {}, C.defaultdict(list)
    for m, path in [(m.name, m) for m in sorted((HOME.parent / 'Machines').iterdir())] + [
        ('SYSTEM', HOME.parent / 'Frame')
    ]:
        for r in schedule.rd(path / 'parts.csv'):
            for i in r['ids'].split():
                own[m, i] = f'{"Frame" if m == "SYSTEM" else m}_{r["no"]}'
    for i, x in D[1].items():
        t = x['part'].split('/')[-1].strip()
        n = own.get((x['module'], t)) or own.get((x['module'], t.split('#')[0]))
        if i in h and n:
            jobs[n].append(i)
    return h, jobs, next(v for k, v in h.items() if k.startswith('X'))


def rows(found):
    """data/jobs.csv from what was found."""
    import plan

    h, study, added = by_hand()
    out = []
    for n, r in plan.tables()[0].items():
        metal = plan.metal_of(r['material'])
        key = r['shape'] + metal[0] if r['shape'] and metal else ''
        hand = sum(h[i] for i in study[n]) / len(study[n]) if study.get(n) else added
        q = found.get(key)
        asked = plan.sizes_of(n)
        row = dict(part=n, list='', lies='', place=r['place'], pieces=r['pieces'], line=r['line'], size=r['size'], takes='no', why=r['why'], edges_mm='', left_mm='', sizes=len(asked), sizes_left=len(asked), inspected='', cell_s='', hand_s=round(hand, 1), rest_s='')  # fmt: skip
        if not key:
            row['why'] = (
                r['why']
                or f'{r["material"] or "no material on the list"}: brush, feed and filter are for aluminium and steel'
            )
        elif q is None:
            row['why'] = 'not looked at yet'
        elif q['why']:
            row['why'] = q['why']
        else:
            done = C.Counter(tuple(v) for v in q['sizes'])
            open_ = []
            for v in asked:
                if done[v.key]:
                    done[v.key] -= 1
                else:
                    open_.append(v)
            left = max(q['edges'] - q['cone'] - q['brush'], 0.0)
            why = [f'{q[k]:.0f} mm {t}' for k, t in (('rims', 'of rims of holes in its sides'), ('under', 'of edges in corners, slots and beside steps'), ('upright', 'of upright corners')) if q[k] > 1]  # fmt: skip
            why += [q['note']] * bool(q['note']) + [f'{v.what.split(":")[0]}' for v in open_]
            whole = left <= max(FEW, SHARE * q['edges']) and not open_
            row |= dict(list=key, lies=q['lies'], takes='yes' if whole else 'partly', why='' if whole else ', '.join(why).replace(';', ','), edges_mm=round(q['edges']), left_mm=round(left), sizes_left=len(open_), inspected=' '.join(v.no for v in asked if v not in open_), cell_s=round(q['s']), rest_s=0 if whole else round(hand * left / max(q['edges'], 1), 1))  # fmt: skip
        out.append(row)
    return out


def write(path, out):
    with open(path, 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(out)


def worst(found, tests):
    """The lists that ask most of the cell, one for each way to be hard."""
    good = [k for k, q in found.items() if not q['why'] and not tests[k]['bad']]
    size = lambda k: sorted(found[k]['size'])  # noqa: E731
    hard = dict(
        friction=lambda k: tests[k]['friction'],
        long=lambda k: -found[k]['size'][1],
        wide=lambda k: -found[k]['size'][0],
        thick=lambda k: -found[k]['size'][2],
        thin=lambda k: size(k)[0],
        small=lambda k: size(k)[2],
        heavy=lambda k: -found[k]['kg'],
        moves=lambda k: -len(found[k]['rows']),
        regrips=lambda k: -found[k]['regrips'],
        narrow=lambda k: tests[k]['narrow'],
    )
    return list(dict.fromkeys(min(good, key=lambda k: (f(k), k)) for f in hard.values()))


def play():
    """A second opinion on the hardest lists: the program that also plays the sample moves of the four cells."""
    import cellclash as cc

    read, cc.rows = cc.rows, lambda cell, name: read(cell, WORST.get(name, name))
    bad = 0
    for m in dict.fromkeys(r['motor'] for r in cc.rows('Gauge', 'data/moves.csv')):
        p = cc.Play(cc.Cell('Gauge'), m, False)
        said = [f'{a} ({b})' for a, b in p.hits.items()] + sorted(p.beyond)
        bad += bool(said)
        print(f'{m}: {p.poses} positions, {said or "nothing meets"}', flush=True)
    return bad


def main():
    if '--play' in sys.argv:
        return play()
    import plan

    arg = lambda k, d: int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d  # noqa: E731
    global KEEP
    if '--fresh' in sys.argv:
        KEEP = pathlib.Path(tempfile.mkdtemp())
    KEEP.mkdir(exist_ok=True)
    keys = sorted(plan.equal_parts())
    every, proof = arg('--every', 1), '--no-proof' not in sys.argv
    if '--check' in sys.argv:
        proof = False
    keys = keys[::every]
    began, found, tests = time.time(), {}, {}
    with cf.ProcessPoolExecutor(arg('--procs', 2), initializer=keep_in, initargs=(KEEP,)) as pool:
        for i, (key, q, r) in enumerate(pool.map(one, [(k, proof) for k in keys], chunksize=4)):
            found[key], tests[key] = q, r
            if q['why'].startswith('FAULT'):
                print(key, plan.equal_parts()[key][0], q['why'], flush=True)
            for b in (r or dict(bad=[]))['bad']:
                print(key, plan.equal_parts()[key][0], b, flush=True)
            if i % 50 == 49:
                print(f'   {i + 1} of {len(keys)}, {time.time() - began:.0f} s', flush=True)
    good = [k for k, q in found.items() if not q['why']]
    if proof:
        wrong = [k for k in good if tests[k]['bad']]
        print(f'{len(keys)} different parts, {len(good)} with moves, {sum(len(found[k]["rows"]) for k in good)} moves, {sum(tests[k]["places"] for k in good)} places looked at, {len(wrong)} lists with a fault')  # fmt: skip
    if every > 1:
        return bool(proof and wrong)
    out = rows(found)
    for what, col in (('pieces of the first line', 'pieces'), ('pieces of the whole line', 'line')):
        n = C.Counter()
        for r in out:
            if not r['place'].startswith('cell'):
                n[r['takes']] += int(r[col])
        print(what, dict(n))
    print(
        'parts of the cells and the linear unit',
        dict(C.Counter(r['takes'] for r in out if r['place'].startswith('cell'))),
    )
    if '--check' in sys.argv:
        with open(JOBS, encoding='utf8', newline='') as f:
            old = list(csv.DictReader(f)) != [{k: str(v) for k, v in r.items()} for r in out]
        with open(PROVED, encoding='utf8', newline='') as f:
            seen = {r['list']: r['sum'] for r in csv.DictReader(f) if not r['faults']}
        gone = [
            k for k in good if seen.get(k) != digest(json.dumps(found[k]['rows']), json.dumps(found[k]['pieces']))[:12]
        ]
        print(f'data/jobs.csv is {"old" if old else "the one of today"}. Lists that are not proved: {len(gone)}')
        return bool(old or gone)
    write(JOBS, out)
    if proof:
        write(PROVED, [dict(list=k, moves=len(found[k]['rows']), places=t['places'], edges_mm=t.get('edges', ''), cone_mm=t.get('cone', ''), brush_mm=t.get('brush', ''), narrow=t.get('narrow', ''), wide=t.get('wide', ''), friction=t.get('friction', ''), faults='; '.join(t['bad']), sum=t['sum']) for k in good for t in [tests[k]]])  # fmt: skip
        hard = worst(found, tests)
        write(HOME / WORST['data/moves.csv'], [r for k in hard for r in found[k]['rows']])
        write(HOME / WORST['data/pieces.csv'], [r for k in hard for r in found[k]['pieces']])
        return bool(wrong)


if __name__ == '__main__':
    sys.exit(main())
