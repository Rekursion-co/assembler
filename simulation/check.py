"""Does simulation/factory.js still agree with the design? Compares machines, places, days and parts with the tables in design/."""

import base64, csv, json, math, pathlib, re, sys, zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ROOT / 'design'
sys.path.insert(0, str(D / 'src'))
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def load(path=ROOT / 'simulation/factory.js'):
    t = path.read_text(encoding='ascii')
    s, p = (zlib.decompress(base64.b64decode(re.search(rf'{k}:"([^"]+)"', t)[1])) for k in ('shapes', 'plan'))
    return s, json.loads(p)


def faults(shapes, plan):
    import rails

    bad = []
    say = lambda ok, text: ok or bad.append(text)
    folders = {p.name for p in (D / 'Machines').iterdir() if p.is_dir()}
    say(set(plan['types']) == folders, f'machines differ: {sorted(set(plan["types"]) ^ folders)}')
    T, M = rails.mounts()
    days = {}
    for r in rd(D / 'data/schedule_people.csv'):
        days.setdefault(r['machine'], {})[r['task']] = [float(r['start_s']) / 86400, float(r['end_s']) / 86400]
    built = {n for n, w in days.items() if 'assemble' in w and (n in folders or n.startswith('N02'))}
    say({m['name'] for m in plan['machines']} == built, 'not the machines of the schedule')
    for m in plan['machines']:
        w = days.get(m['name'], {})
        for k, task in (('build', 'assemble'), ('test', 'test on bench'), ('line', 'into the line')):
            say(
                task not in w or max(abs(a - b) for a, b in zip(m.get(k, [99, 99]), w[task])) < 0.002,
                f'{m["name"]}: {task} is on another day in the schedule',
            )
        t = plan['types'][m['type']]
        say(
            m['offset'] == T[m['name']]['offset'] and m['mount'] == M[m['name']]['offset'],
            f'{m["name"]}: stands somewhere else in the layout',
        )
        say(
            all(x <= m['build'][0] + 0.002 for x in m['made']),
            f'{m["name"]}: a part is ready after its assembly has begun',
        )
        a = [v * s + o for v, s, o in zip(t['origin'], m['sign'], m['mount'])]
        a = [-a[1], a[0], a[2]] if m['yaw'] else a
        x, y, z = (u + v for u, v in zip(a, m['offset']))
        say(0 < x < 6000 and 0 < y < 3000 and -10 < z < 2800, f'{m["name"]}: not inside the frame')
    for n, t in plan['types'].items():
        drawn = {i for r in rd(D / f'Machines/{n}/parts.csv') for i in r['ids'].split()}
        shown = {p[3] for p in t['pieces'] if p[3]}
        say(shown <= drawn, f'{n}: shows parts that the list does not have {sorted(shown - drawn)[:4]}')
        say(t['v'] + 8 * t['nv'] <= len(shapes) and t['f'] + 4 * t['nf'] <= len(shapes), f'{n}: shapes are cut off')
        say(all(math.isfinite(v) for p in t['pieces'] for v in p[4:]), f'{n}: a size is not a number')
    fr = json.loads((D / 'data/frame_source.json').read_text())
    say([f[1:7] for f in plan['frame']] == [[round(v, 1) for v in r[1:7]] for r in fr], 'the frame has changed')
    n = len({r['job'] for r in rd(D / 'data/schedule_ops.csv')})
    say(plan['parts'] == n, f'{plan["parts"]} jobs, the schedule has {n}')
    return bad


def dark(page):
    """Models inside a page whose faces do not say where they point. GitHub shows those in black."""
    from models import facing

    bad, seen = [], 0
    for name, text in re.findall(r'<!-- stl ([\d.]+) \d+ -->(.*?)<!-- /stl -->', page, re.S):
        w = [[float(x) for x in m] for m in re.findall(r'(?:normal|vertex) (\S+) (\S+) (\S+)', text)]
        faces = [w[i : i + 4] for i in range(0, len(w), 4)]
        n = sum(math.dist(f[0], facing(*f[1:])) > 0.02 for f in faces)
        seen += len(faces)
        if n or not faces:
            bad.append(f'README, model of day {name}: {n} of {len(faces)} faces point nowhere or the wrong way')
    return bad if seen else ['README: no model found']


if __name__ == '__main__':
    shapes, plan = load()
    page = (ROOT / 'README.md').read_text(encoding='utf-8')
    bad = faults(shapes, plan) + dark(page)
    [print('WRONG', b) for b in bad[:12]]
    # the check must notice faults
    a, b, c = (json.loads(json.dumps(plan)) for _ in range(3))
    a['machines'][5]['build'][0] += 0.5
    b['machines'][7]['offset'][0] += 900
    c['frame'][3][3] += 20
    missed = [n for n, p in (('day', a), ('place', b), ('frame', c)) if len(faults(shapes, p) + dark(page)) <= len(bad)]
    missed += ['black model'] * (len(dark(re.sub(r'normal .*', 'normal 0 0 0', page, count=1))) <= len(dark(page)))
    print(
        f"{len(plan['machines'])} machines, {plan['parts']} jobs, {len(plan['frame'])} frame parts, end on day {plan['end']} | faults {len(bad)} | planted faults missed: {missed or 'none'}"
    )
    sys.exit(bool(bad or missed))
